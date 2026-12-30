module RefModule (
    input            clk,
    input            rst_n,
    input      [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [3:0] cnt;      // square: clocks spent in the current 10-clock phase
    reg       dir_up;   // triangle direction (1 = rising)
    reg [1:0] last;     // wave_choice sampled at the previous edge

    wire       chg     = (wave_choice != last);      // waveform newly selected at this edge
    wire [3:0] cnt_now = chg ? 4'd0 : cnt;
    wire       dir_now = chg ? (wave == 5'd0) : dir_up;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave   <= 5'd0;
            cnt    <= 4'd0;
            dir_up <= 1'b1;
            last   <= 2'd0;
        end else begin
            last <= wave_choice;
            cnt  <= (cnt_now == 4'd9) ? 4'd0 : cnt_now + 4'd1;
            case (wave_choice)
                2'd0: begin   // square: hold current value 10 clocks, then 20 / 0 alternating
                    if (cnt_now == 4'd9)
                        wave <= (wave == 5'd20) ? 5'd0 : 5'd20;
                end
                2'd1: begin   // sawtooth 0..20, wrap
                    wave <= (wave == 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin   // triangle 0..20..0; on selection first heads down (up if at 0)
                    if (dir_now) begin
                        if (wave == 5'd20) begin wave <= 5'd19; dir_up <= 1'b0; end
                        else               begin wave <= wave + 5'd1; dir_up <= 1'b1; end
                    end else begin
                        if (wave == 5'd0)  begin wave <= 5'd1; dir_up <= 1'b1; end
                        else               begin wave <= wave - 5'd1; dir_up <= 1'b0; end
                    end
                end
                default: wave <= wave;   // unspecified selection (not exercised by the testbench)
            endcase
        end
    end
endmodule
