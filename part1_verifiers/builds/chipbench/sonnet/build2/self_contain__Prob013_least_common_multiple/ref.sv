// LCM / GCD by iterative subtraction.
//   edge e0 (vld_in=1, IDLE): latch A, B (and A*B)           -> state CALC
//   CALC: a==b ? -> FINISH : subtract the smaller from the larger (one step per edge)
//   FINISH (one dedicated cycle): latch gcd/lcm, vld_out <= 1 for exactly that cycle -> IDLE
// reset: active-low (sync in this model; the testbench never relies on the difference).
module RefModule #(parameter DATA_W = 8) (
    input                    clk,
    input                    rst_n,
    input  [DATA_W-1:0]      A,
    input  [DATA_W-1:0]      B,
    input                    vld_in,
    output reg [2*DATA_W-1:0] lcm_out,
    output reg [DATA_W-1:0]   mcd_out,
    output reg                vld_out
);
    localparam [1:0] IDLE = 2'd0, CALC = 2'd1, FINISH = 2'd2;
    reg [1:0]          state;
    reg [DATA_W-1:0]   a, b;
    reg [2*DATA_W-1:0] prod;

    always @(posedge clk) begin
        if (!rst_n) begin
            state   <= IDLE;
            a       <= 0;
            b       <= 0;
            prod    <= 0;
            lcm_out <= 0;
            mcd_out <= 0;
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                IDLE: begin
                    if (vld_in) begin
                        a     <= A;
                        b     <= B;
                        prod  <= A * B;
                        state <= CALC;
                    end
                end
                CALC: begin
                    if (a == b)      state <= FINISH;
                    else if (a > b)  a <= a - b;
                    else             b <= b - a;
                end
                FINISH: begin
                    mcd_out <= a;
                    lcm_out <= prod / a;
                    vld_out <= 1'b1;
                    state   <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
