// Reference: square / sawtooth / triangle generator, async active-low reset.
//  square  : counter cleared while another wave is selected (and by reset);
//            wave <= 20 on the 10th square edge, 0 on the 20th, period 20.
//  sawtooth: wave <= (wave==20) ? 0 : wave+1.
//  triangle: counts down from the current value when selected (up at once if
//            0); turns at 0 and 20, one step per clock.
module RefModule (
    input            clk,
    input            rst_n,
    input      [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [4:0] sq_cnt;
    reg       up;     // triangle direction (1 = counting up)

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave   <= 5'd0;
            sq_cnt <= 5'd0;
            up     <= 1'b0;
        end else begin
            sq_cnt <= 5'd0;
            up     <= 1'b0;
            case (wave_choice)
                2'd0: begin
                    sq_cnt <= (sq_cnt == 5'd19) ? 5'd0 : sq_cnt + 5'd1;
                    if (sq_cnt == 5'd9)       wave <= 5'd20;
                    else if (sq_cnt == 5'd19) wave <= 5'd0;
                end
                2'd1: begin
                    wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin
                    if (wave == 5'd0) begin
                        wave <= 5'd1;  up <= 1'b1;
                    end else if (wave >= 5'd20) begin
                        wave <= 5'd19; up <= 1'b0;
                    end else if (up) begin
                        wave <= wave + 5'd1; up <= 1'b1;
                    end else begin
                        wave <= wave - 5'd1; up <= 1'b0;
                    end
                end
                default: wave <= 5'bx;   // wave_choice = 3 is never applied
            endcase
        end
    end
endmodule
