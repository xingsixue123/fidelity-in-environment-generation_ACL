// Reference model: sequential LCM / GCD unit (8-bit operands, 16-bit LCM).
// Timeline (clock edge E0 = edge that samples vld_in=1 in IDLE):
//   E0        : A, B and A*B are latched, FSM -> CALC
//   CALC      : one subtractive-Euclid step per clock edge (larger := larger - smaller)
//   next edge after the registers became equal : FSM -> FINISH ("detects A==B")
//   FINISH    : at its clock edge mcd_out <= gcd, lcm_out <= A*B/gcd, vld_out <= 1 (one cycle) and FSM -> IDLE
// i.e. the result and the valid pulse appear one dedicated Finish cycle after the equality has
// been detected, never in the cycle in which equality is detected. If n subtractions are needed,
// vld_out is high in the cycle after edge E0+n+2.
// rst_n active low clears everything (modelled asynchronous; the testbench only compares where
// sync/async implementations agree). Zero operands are outside the spec (never applied).
module RefModule (
    input             clk,
    input             rst_n,
    input      [7:0]  A,
    input      [7:0]  B,
    input             vld_in,
    output reg [15:0] lcm_out,
    output reg [7:0]  mcd_out,
    output reg        vld_out
);
    localparam [1:0] ST_IDLE = 2'd0, ST_CALC = 2'd1, ST_FIN = 2'd2;

    reg [1:0]  st;
    reg [7:0]  ra, rb;
    reg [15:0] prod;
    reg [7:0]  g;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st      <= ST_IDLE;
            ra      <= 8'd0;
            rb      <= 8'd0;
            prod    <= 16'd0;
            lcm_out <= 16'd0;
            mcd_out <= 8'd0;
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (st)
                ST_IDLE: begin
                    if (vld_in) begin
                        ra   <= A;
                        rb   <= B;
                        prod <= A * B;
                        st   <= ST_CALC;
                    end
                end
                ST_CALC: begin
                    if (ra == rb || ra == 8'd0 || rb == 8'd0)
                        st <= ST_FIN;
                    else if (ra > rb)
                        ra <= ra - rb;
                    else
                        rb <= rb - ra;
                end
                ST_FIN: begin
                    g = (ra == 8'd0) ? rb : ra;
                    mcd_out <= g;
                    lcm_out <= (g == 8'd0) ? 16'd0 : (prod / g);
                    vld_out <= 1'b1;
                    st      <= ST_IDLE;
                end
                default: st <= ST_IDLE;
            endcase
        end
    end
endmodule
