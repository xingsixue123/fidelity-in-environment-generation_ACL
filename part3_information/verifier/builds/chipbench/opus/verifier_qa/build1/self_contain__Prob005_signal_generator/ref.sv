// Reference: signal generator (async active-low reset to 0).
//  square (0): a counter restarts whenever another waveform is selected (and at reset); wave keeps
//              its value for the first 9 edges, becomes 20 at the 10th edge and 0 at the 20th, period 20.
//  sawtooth(1): wave = (wave == 20) ? 0 : wave + 1.
//  triangle(2): when selected it first counts down from the current value (up if it is 0), one
//              step per clock, turning at 0 and 20.
module RefModule (
    input            clk,
    input            rst_n,
    input      [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [4:0] cnt;
    reg       down;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0;
            cnt  <= 5'd0;
            down <= 1'b1;
        end else begin
            case (wave_choice)
                2'd0: begin
                    down <= 1'b1;
                    if (cnt == 5'd19) begin
                        cnt  <= 5'd0;
                        wave <= 5'd0;
                    end else begin
                        cnt <= cnt + 5'd1;
                        if (cnt == 5'd9) wave <= 5'd20;
                    end
                end
                2'd1: begin
                    cnt  <= 5'd0;
                    down <= 1'b1;
                    wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin
                    cnt <= 5'd0;
                    if (wave == 5'd0) begin
                        wave <= 5'd1;  down <= 1'b0;
                    end else if (wave >= 5'd20) begin
                        wave <= 5'd19; down <= 1'b1;
                    end else if (down) begin
                        wave <= wave - 5'd1;
                    end else begin
                        wave <= wave + 5'd1;
                    end
                end
                default: wave <= 5'bxxxxx;   // wave_choice = 3 is never applied
            endcase
        end
    end
endmodule
