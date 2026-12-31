# ParkSense

ParkSense is a student prototype that predicts how many parking spaces will be free at KLCC, Kuala Lumpur, at a chosen date and time. It was made for the CCS3600 Artificial Intelligence group project.

## What it does

- **Forecast:** choose a date in 2027 and an arrival time to see the predicted free spaces, how busy it will be and the best time to arrive.
- **Live map demo:** a parking map with numbered spaces that updates by itself every 2 seconds.
- Works on phones and can be added to the home screen.

> **This is a prototype.** Forecasts are based on parking records from 2016 to 2017, so conditions today may be different. The live map uses a sample layout and simulated cars. It does not show real parking at KLCC.

## The AI model

We compared three models with a simple weekday and time average. They were trained on the earliest 80% of days and tested on the latest 20%.

| Model | Average error (MAE) | % of capacity | R² |
| --- | --- | --- | --- |
| Simple average | 665 spaces | 12.1% | 0.485 |
| Linear Regression | 795 spaces | 14.5% | 0.273 |
| Decision Tree | 618 spaces | 11.2% | 0.559 |
| **Random Forest** | **605 spaces** | **11.0%** | **0.575** |

The app uses Random Forest. Capacity is taken as 5,500 spaces, which is our estimate from the data and not an official figure.

## How to run it

You need Python 3.10 or newer.

1. Install the packages:

   ```
   python -m pip install -r requirements.txt
   ```

2. Download the [KLCC Parking Occupancy dataset](https://www.kaggle.com/datasets/mypapit/klccparking) from Kaggle. Put the text file in this folder and name it `parking-klcc-2016-2017.txt`. The data is not included in this repository.

3. Clean the data, train the model and start the app:

   ```
   python clean_klcc_data.py
   python train_klcc_model.py
   python app.py
   ```

4. Open http://127.0.0.1:5000 in a browser.

## Files

| File | Purpose |
| --- | --- |
| `clean_klcc_data.py` | Cleans the raw data and adds the calendar features |
| `train_klcc_model.py` | Trains and compares the models, then saves the best one |
| `make_calendar_2027.py` | Makes `calendar_2027.csv`, the holiday calendar used for forecasts |
| `predict.py` | Turns a date and time into a forecast |
| `live.py`, `layout.json` | Run the live map and set its layout |
| `app.py` | Starts the web app |
| `templates`, `static` | The web page, its styles and scripts |

## Data source

mypapit. *KLCC Parking Occupancy 2016* [Dataset]. Kaggle. https://www.kaggle.com/datasets/mypapit/klccparking

Licence: [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). We cleaned the data and added calendar features. If you share a changed version of the data, credit the author and use the same licence.

The dataset's author asks users to cite this paper:

Ismail, M. H., Razak, T. R., Gining, R. A. J. M., Fauzi, S. S. M., & Abdul-Aziz, A. (2021). Predicting vehicle parking space availability using multilayer perceptron neural network. *IOP Conference Series: Materials Science and Engineering*, 1176(1), 012035. https://doi.org/10.1088/1757-899X/1176/1/012035
