`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: square / sawtooth / triangle generator on a 0..20 scale.
// A "selection" happens at the first edge that samples a wave_choice different from the one
// sampled at the previous edge (after reset the previous choice counts as 0).
//  square  : wave keeps its value for the edges 1..9 after the selection (10 clocks counting the
//            cycle in which the new choice is present), toggles 20/0 at the 10th edge and then
//            every 10 edges (from a value other than 20 it goes to 20 first).
//  sawtooth: wave+1, 20 wraps to 0.
//  triangle: on selection it goes down from the current value (up if the value is 0); bounces
//            between 0 and 20 one step per clock.
// rst_n: asynchronous, active low (wave=0, square phase restarts).
// ALT=1 models the second accepted reading of "keeps its current value for 10 clocks":
// the value is kept for edges 1..10 and the first toggle is at the 11th edge (then every 10).
// The testbench accepts a design that matches either reading over the whole run.
module RefModule #(parameter ALT = 0) (
    input            clk,
    input            rst_n,
    input      [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [3:0] sq_n;      // edges since the last square toggle / selection
    reg       going_up;  // triangle direction
    reg [1:0] prev_sel;
    reg       first;     // first hold after a selection / reset (ALT=1: one edge longer)

    wire       fresh = (wave_choice != prev_sel);
    wire [3:0] sq_eff = fresh ? 4'd0 : sq_n;
    wire       up_eff = fresh ? (wave == 5'd0) : going_up;
    wire       first_eff = fresh ? 1'b1 : first;
    wire [3:0] sq_last = (ALT != 0 && first_eff) ? 4'd10 : 4'd9;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0; sq_n <= 4'd0; going_up <= 1'b1; prev_sel <= 2'd0; first <= 1'b1;
        end else begin
            prev_sel <= wave_choice;
            case (wave_choice)
                2'd0: begin
                    if (sq_eff == sq_last) begin
                        wave  <= (wave == 5'd20) ? 5'd0 : 5'd20;
                        sq_n  <= 4'd0;
                        first <= 1'b0;
                    end else begin
                        sq_n  <= sq_eff + 4'd1;
                        first <= first_eff;
                    end
                end
                2'd1: wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                2'd2: begin
                    if (up_eff) begin
                        if (wave >= 5'd20) begin wave <= 5'd19; going_up <= 1'b0; end
                        else               begin wave <= wave + 5'd1; going_up <= 1'b1; end
                    end else begin
                        if (wave == 5'd0) begin wave <= 5'd1; going_up <= 1'b1; end
                        else              begin wave <= wave - 5'd1; going_up <= 1'b0; end
                    end
                end
                default: wave <= 5'bx;     // wave_choice=3 not specified (never applied)
            endcase
        end
    end
endmodule
