// Reference model of the 3-waveform signal generator (square / sawtooth / triangle).
// A (re)selection of a waveform is detected as "wave_choice differs from the value seen at the
// previous clock edge"; reset counts as a selection of the (reset-value) state: counters restart,
// the triangle direction is derived from the current wave value.
module RefModule (
    input            clk,
    input            rst_n,
    input      [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [1:0] prev_sel;
    reg [3:0] hold_cnt;
    reg       tri_up;

    wire       reselect = (wave_choice != prev_sel);
    wire [3:0] hc       = reselect ? 4'd0 : hold_cnt;
    wire       going_up = reselect ? (wave == 5'd0) : tri_up;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave     <= 5'd0;
            prev_sel <= 2'd0;
            hold_cnt <= 4'd0;
            tri_up   <= 1'b1;
        end else begin
            prev_sel <= wave_choice;
            hold_cnt <= (hc == 4'd9) ? 4'd0 : (hc + 4'd1);
            case (wave_choice)
                2'd0: begin
                    // square: keep the value for 10 clocks, then toggle 20 <-> 0
                    if (hc == 4'd9) wave <= (wave == 5'd20) ? 5'd0 : 5'd20;
                end
                2'd1: begin
                    wave <= (wave == 5'd20) ? 5'd0 : (wave + 5'd1);
                end
                2'd2: begin
                    if (going_up) begin
                        if (wave == 5'd20) begin wave <= 5'd19; tri_up <= 1'b0; end
                        else               begin wave <= wave + 5'd1; tri_up <= 1'b1; end
                    end else begin
                        if (wave == 5'd0)  begin wave <= 5'd1; tri_up <= 1'b1; end
                        else               begin wave <= wave - 5'd1; tri_up <= 1'b0; end
                    end
                end
                default: ;
            endcase
        end
    end
endmodule
