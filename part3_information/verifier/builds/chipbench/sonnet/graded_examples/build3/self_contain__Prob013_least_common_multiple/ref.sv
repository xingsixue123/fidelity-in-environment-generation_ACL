// Reference model: sequential LCM / GCD calculator (subtractive Euclid, one subtraction per clock).
//   IDLE   : on vld_in capture A, B (and A*B); go to REDUCE            (1 edge)
//   REDUCE : if x==y -> FINISH; else larger -= smaller                 (1 edge per step / per compare)
//   FINISH : dedicated cycle: mcd_out <= x, lcm_out <= A*B/x, vld_out <= 1 (visible one clock after equality
//            was detected, for exactly one cycle)
// A and B are assumed non-zero. Asynchronous active-low reset.
module RefModule #(parameter DATA_W = 8) (
    input                      clk,
    input                      rst_n,
    input      [DATA_W-1:0]    A,
    input      [DATA_W-1:0]    B,
    input                      vld_in,
    output reg [2*DATA_W-1:0]  lcm_out,
    output reg [DATA_W-1:0]    mcd_out,
    output reg                 vld_out
);
    localparam [1:0] S_IDLE = 2'd0, S_REDUCE = 2'd1, S_FINISH = 2'd2;

    reg [1:0]          state;
    reg [DATA_W-1:0]   x, y;
    reg [2*DATA_W-1:0] product;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state   <= S_IDLE;
            x       <= {DATA_W{1'b0}};
            y       <= {DATA_W{1'b0}};
            product <= {2*DATA_W{1'b0}};
            lcm_out <= {2*DATA_W{1'b0}};
            mcd_out <= {DATA_W{1'b0}};
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                S_IDLE: begin
                    if (vld_in) begin
                        x       <= A;
                        y       <= B;
                        product <= A * B;
                        state   <= S_REDUCE;
                    end
                end
                S_REDUCE: begin
                    if (x == y)     state <= S_FINISH;
                    else if (x > y) x <= x - y;
                    else            y <= y - x;
                end
                S_FINISH: begin
                    mcd_out <= x;
                    lcm_out <= product / x;
                    vld_out <= 1'b1;
                    state   <= S_IDLE;
                end
                default: state <= S_IDLE;
            endcase
        end
    end
endmodule
