// Reference: signal generator (square / sawtooth / triangle), wave in 0..20, async active-low reset to 0.
// Selecting a waveform (any change of wave_choice, or reset release) re-arms it from the current value of wave:
//  - square   : keep current value for 10 clocks, then toggle 20/0 every 10 clocks
//  - sawtooth : +1 per clock, 20 -> 0
//  - triangle : counts down to 0 first (up immediately if wave==0), then bounces between 0 and 20
module RefModule (
    input        clk,
    input        rst_n,
    input  [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [1:0] last;     // wave_choice seen at the previous clock edge
    reg [3:0] cnt;      // clocks spent in the current square phase
    reg       up;       // triangle direction

    wire       chg     = (wave_choice != last);
    wire [3:0] cnt_now = chg ? 4'd0 : cnt;
    wire       up_now  = chg ? (wave == 5'd0) : up;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0;
            last <= 2'd0;
            cnt  <= 4'd0;
            up   <= 1'b1;
        end else begin
            last <= wave_choice;
            cnt  <= (cnt_now == 4'd9) ? 4'd0 : cnt_now + 4'd1;
            case (wave_choice)
                2'd0: begin
                    if (cnt_now == 4'd9) wave <= (wave == 5'd20) ? 5'd0 : 5'd20;
                end
                2'd1: begin
                    wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin
                    if (up_now) begin
                        if (wave >= 5'd20) begin wave <= 5'd19; up <= 1'b0; end
                        else               begin wave <= wave + 5'd1; up <= 1'b1; end
                    end else begin
                        if (wave == 5'd0)  begin wave <= 5'd1; up <= 1'b1; end
                        else               begin wave <= wave - 5'd1; up <= 1'b0; end
                    end
                end
                default: ;
            endcase
        end
    end
endmodule
