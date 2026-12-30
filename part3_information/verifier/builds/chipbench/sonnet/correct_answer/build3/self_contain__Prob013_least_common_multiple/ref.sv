// Reference model: iterative (subtractive Euclid) LCM / GCD unit.
//   IDLE : wait for vld_in, latch A, B and the product A*B
//   CALC : one subtraction per clock (larger -= smaller) until the two registers are equal
//   FIN  : one dedicated Finish cycle after equality was detected: mcd_out <= converged value,
//          lcm_out <= A*B / gcd, vld_out pulses for exactly this one cycle
// rst_n: active-low reset (asynchronous here).
module RefModule #(
    parameter DATA_W = 8
) (
    input                    clk,
    input                    rst_n,
    input  [DATA_W-1:0]      A,
    input  [DATA_W-1:0]      B,
    input                    vld_in,
    output reg [2*DATA_W-1:0] lcm_out,
    output reg [DATA_W-1:0]   mcd_out,
    output reg               vld_out
);
    localparam [1:0] ST_IDLE = 2'd0, ST_CALC = 2'd1, ST_FIN = 2'd2;

    reg [1:0]          st;
    reg [DATA_W-1:0]   x, y;
    reg [2*DATA_W-1:0] prod;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st      <= ST_IDLE;
            x       <= {DATA_W{1'b0}};
            y       <= {DATA_W{1'b0}};
            prod    <= {2*DATA_W{1'b0}};
            lcm_out <= {2*DATA_W{1'b0}};
            mcd_out <= {DATA_W{1'b0}};
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (st)
                ST_IDLE: begin
                    if (vld_in) begin
                        x    <= A;
                        y    <= B;
                        prod <= A * B;
                        st   <= ST_CALC;
                    end
                end
                ST_CALC: begin
                    if (x == y || x == 0 || y == 0) st <= ST_FIN;       // converged
                    else if (x > y)                  x  <= x - y;
                    else                             y  <= y - x;
                end
                ST_FIN: begin
                    if (x == 0 || y == 0) begin
                        mcd_out <= x | y;
                        lcm_out <= {2*DATA_W{1'b0}};
                    end else begin
                        mcd_out <= x;
                        lcm_out <= prod / x;
                    end
                    vld_out <= 1'b1;
                    st      <= ST_IDLE;
                end
                default: st <= ST_IDLE;
            endcase
        end
    end
endmodule
