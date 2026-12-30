// Reference model: LCM / GCD by iterative subtraction (Euclid), one reduction step per clock.
//   IDLE : vld_in -> latch A, B (and the product A*B), go RUN
//   RUN  : a==b -> go FIN ; else the larger value is reduced by the smaller one
//   FIN  : dedicated finish cycle: gcd/lcm latched, vld_out pulses for exactly one cycle (visible after this edge)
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
    localparam [1:0] ST_IDLE = 2'd0, ST_RUN = 2'd1, ST_FIN = 2'd2;
    reg [1:0]  st;
    reg [7:0]  ra, rb;
    reg [15:0] prod;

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
                ST_IDLE: if (vld_in) begin
                    ra   <= A;
                    rb   <= B;
                    prod <= A * B;
                    st   <= ST_RUN;
                end
                ST_RUN: begin
                    if (ra == rb)     st <= ST_FIN;
                    else if (ra > rb) ra <= ra - rb;
                    else              rb <= rb - ra;
                end
                ST_FIN: begin
                    mcd_out <= ra;
                    lcm_out <= prod / ra;
                    vld_out <= 1'b1;
                    st      <= ST_IDLE;
                end
                default: st <= ST_IDLE;
            endcase
        end
    end
endmodule
