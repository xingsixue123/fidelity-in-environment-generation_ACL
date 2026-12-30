`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: GCD by repeated subtraction (one subtraction per clock) and LCM = A*B/GCD.
//  edge 0          : vld_in=1 sampled while idle, operands latched
//  next edges      : while the two values differ, the larger one is reduced by the smaller one
//  edge with equal : equality detected -> finish state
//  next edge       : results registered, vld_out=1 for one cycle; idle again
// lcm_out / mcd_out are only defined while vld_out=1 (X otherwise); operands are never 0 in the
// testbench.  The reset style is not specified.
// ALT=1 models the second accepted reading of the clarification: the results are registered at
// the edge that detects equality and vld_out is high during the Finish cycle (one cycle earlier).
// The testbench accepts a design that matches either reading over the whole run.
module RefModule #(parameter ALT = 0) (
    input             clk,
    input             rst_n,
    input      [7:0]  A,
    input      [7:0]  B,
    input             vld_in,
    output     [15:0] lcm_out,
    output     [7:0]  mcd_out,
    output reg        vld_out
);
    localparam [1:0] IDLE = 2'd0, RUN = 2'd1, FIN = 2'd2;
    reg [1:0]  st;
    reg [7:0]  x, y;
    reg [15:0] prod, lcm_q;
    reg [7:0]  gcd_q;
    assign lcm_out = vld_out ? lcm_q : 16'bx;
    assign mcd_out = vld_out ? gcd_q : 8'bx;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st <= IDLE; vld_out <= 1'b0; x <= 8'd0; y <= 8'd0; prod <= 16'd0;
        end else begin
            vld_out <= 1'b0;
            case (st)
                IDLE: if (vld_in) begin x <= A; y <= B; prod <= A * B; st <= RUN; end
                RUN:  begin
                    if (x == y) begin
                        st <= FIN;
                        if (ALT != 0) begin gcd_q <= x; lcm_q <= prod / x; vld_out <= 1'b1; end
                    end
                    else if (x > y) x <= x - y;
                    else            y <= y - x;
                end
                FIN:  begin
                    if (ALT == 0) begin gcd_q <= x; lcm_q <= prod / x; vld_out <= 1'b1; end
                    st <= IDLE;
                end
                default: st <= IDLE;
            endcase
        end
    end
endmodule
