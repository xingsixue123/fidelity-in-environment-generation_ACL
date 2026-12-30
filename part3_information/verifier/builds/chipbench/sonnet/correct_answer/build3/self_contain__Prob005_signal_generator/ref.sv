// Reference model: signal generator (square / sawtooth / triangle), wave in 0..20, async active-low reset
module RefModule (
    input        clk,
    input        rst_n,
    input  [1:0] wave_choice,
    output reg [4:0] wave
);
    localparam [4:0] TOP = 5'd20;

    reg [1:0] sel_q;      // wave_choice seen at the previous clock edge (selection change detector)
    reg [3:0] hold_cnt;   // clocks elapsed in the current square phase (0..9)
    reg       going_up;   // triangle direction

    wire       fresh   = (wave_choice != sel_q);               // first clock edge of a (re)selection
    wire [3:0] hold_n  = fresh ? 4'd0 : hold_cnt;              // square: restart the 10-clock hold on (re)selection
    wire       up_now  = fresh ? (wave == 5'd0) : going_up;    // triangle: count down first unless already at 0

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave     <= 5'd0;
            sel_q    <= 2'd0;
            hold_cnt <= 4'd0;
            going_up <= 1'b1;
        end else begin
            sel_q    <= wave_choice;
            hold_cnt <= (hold_n == 4'd9) ? 4'd0 : (hold_n + 4'd1);
            case (wave_choice)
                2'd0: begin                                    // square: 10 clocks held, then 20 / 0 alternately
                    if (hold_n == 4'd9)
                        wave <= (wave == TOP) ? 5'd0 : TOP;
                end
                2'd1: begin                                    // sawtooth: +1 per clock, 20 -> 0
                    wave <= (wave == TOP) ? 5'd0 : (wave + 5'd1);
                end
                2'd2: begin                                    // triangle: one step per clock, turn at 0 and 20
                    if (up_now) begin
                        if (wave == TOP) begin wave <= wave - 5'd1; going_up <= 1'b0; end
                        else             begin wave <= wave + 5'd1; going_up <= 1'b1; end
                    end else begin
                        if (wave == 5'd0) begin wave <= wave + 5'd1; going_up <= 1'b1; end
                        else              begin wave <= wave - 5'd1; going_up <= 1'b0; end
                    end
                end
                default: ;                                     // 3 is not specified (never driven by the tb)
            endcase
        end
    end
endmodule
