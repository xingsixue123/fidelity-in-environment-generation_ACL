// Reference model: signal generator (square / sawtooth / triangle), 5-bit wave in 0..20, async active-low reset.
//
// Ref_siggen is the model; FIRST = number of the clock (counted from the selection of the square wave, the first
// edge that samples wave_choice==0 being clock 1) at which the square wave first leaves its initial value (-> 20).
// RefModule uses FIRST=11 ("keeps its current value for 10 clocks": clocks 1..10 keep, wave is 20 after clock 11..20,
// 0 after clock 21..30, ...).  The testbench also instantiates Ref_siggen with FIRST=10 (initial value visible for
// 10 cycles) and accepts a DUT that follows either variant (the prompt allows both readings).
module Ref_siggen #(parameter integer FIRST = 11) (
    input        clk,
    input        rst_n,
    input  [1:0] wave_choice,
    output reg [4:0] wave
);
    integer n;            // square: clocks since selection (kept bounded, periodic part folded)
    integer nn;
    reg     dir_up;       // triangle direction (1 = counting up); 0 whenever the triangle is not being generated

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave   <= 5'd0;
            n      <= 0;
            dir_up <= 1'b0;
        end else begin
            case (wave_choice)
                2'd0: begin                                   // square: keep, then 20 x10, 0 x10, ...
                    dir_up <= 1'b0;
                    nn = n + 1;
                    if (nn == FIRST)
                        wave <= 5'd20;
                    else if (nn > FIRST) begin
                        if (((nn - FIRST) % 20) == 0)       wave <= 5'd20;
                        else if (((nn - FIRST) % 20) == 10) wave <= 5'd0;
                    end
                    if (nn >= FIRST + 20) n <= nn - 20; else n <= nn;
                end
                2'd1: begin                                   // sawtooth: +1 per clock, 20 -> 0
                    n      <= 0;
                    dir_up <= 1'b0;
                    wave   <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin                                   // triangle: first counts down to 0 unless wave==0
                    n <= 0;
                    if (wave == 5'd0) begin
                        wave   <= 5'd1;
                        dir_up <= 1'b1;
                    end else if (dir_up && wave < 5'd20) begin
                        wave   <= wave + 5'd1;
                    end else if (dir_up) begin                // wave == 20
                        wave   <= 5'd19;
                        dir_up <= 1'b0;
                    end else begin
                        wave   <= wave - 5'd1;
                    end
                end
                default: begin                                // wave_choice==3 is not specified (never stimulated)
                    n      <= 0;
                    dir_up <= 1'b0;
                end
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
    Ref_siggen #(.FIRST(11)) u_core (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave));
endmodule
