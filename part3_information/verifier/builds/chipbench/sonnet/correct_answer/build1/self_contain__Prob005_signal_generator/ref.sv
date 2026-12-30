// Signal generator reference.
//  HOLD = number of clock edges, counted from the first edge that sees the (new) selection,
//  after which a freshly selected square wave makes its first change (to 20).  The spec's
//  "keeps its current value for 10 clocks" is cycle-count ambiguous by one; RefModule uses 10,
//  the testbench also instantiates HOLD=11 and accepts a DUT that follows either consistently.
module Ref_siggen #(parameter HOLD = 10) (
    input            clk,
    input            rst_n,
    input      [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [1:0] last;    // wave_choice seen at the previous edge (0 after reset)
    reg [4:0] cnt;     // edges since the selection / last square toggle
    reg       first;   // square: initial hold not finished yet
    reg       up;      // triangle direction

    wire       chg   = (wave_choice != last);                // a (new) selection is seen at this edge
    wire [4:0] cnt_n = chg ? 5'd0 : cnt;
    wire       fst_n = chg ? 1'b1 : first;
    wire       up_n  = chg ? (wave == 5'd0) : up;            // triangle: count down first unless at 0
    wire [4:0] lim   = fst_n ? (HOLD - 1) : 5'd9;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave  <= 5'd0;
            last  <= 2'd0;
            cnt   <= 5'd0;
            first <= 1'b1;
            up    <= 1'b1;
        end else begin
            last <= wave_choice;
            case (wave_choice)
                2'd0: begin                                   // square 20 / 0, 10 clocks each
                    if (cnt_n == lim) begin
                        wave  <= fst_n ? 5'd20 : ((wave == 5'd20) ? 5'd0 : 5'd20);
                        cnt   <= 5'd0;
                        first <= 1'b0;
                    end else begin
                        cnt   <= cnt_n + 5'd1;
                        first <= fst_n;
                    end
                end
                2'd1: begin                                   // sawtooth 0..20, wrap to 0
                    wave <= (wave == 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin                                   // triangle 0..20..0
                    if (up_n) begin
                        if (wave == 5'd20) begin wave <= 5'd19; up <= 1'b0; end
                        else               begin wave <= wave + 5'd1; up <= 1'b1; end
                    end else begin
                        if (wave == 5'd0)  begin wave <= 5'd1; up <= 1'b1; end
                        else               begin wave <= wave - 5'd1; up <= 1'b0; end
                    end
                end
                default: ;                                    // 3 is unspecified: hold
            endcase
        end
    end
endmodule

module RefModule (
    input        clk,
    input        rst_n,
    input  [1:0] wave_choice,
    output [4:0] wave
);
    Ref_siggen #(.HOLD(10)) u (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave));
endmodule
