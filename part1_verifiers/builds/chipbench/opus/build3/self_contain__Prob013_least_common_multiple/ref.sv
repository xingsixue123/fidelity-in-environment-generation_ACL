// Reference model: GCD/LCM by repeated subtraction. A transaction starts at an edge with vld_in=1
// while idle (A, B captured); one subtraction per cycle until the two values are equal; then one
// Finish cycle latches mcd_out = gcd and lcm_out = A*B/gcd with vld_out high for that one cycle.
// (The testbench checks the results at the vld_out pulse, not the exact number of cycles.)
// Values of lcm_out/mcd_out outside the vld_out cycle are not specified ('x here).
module RefModule #(parameter DATA_W = 8) (
    input                     clk,
    input                     rst_n,
    input      [DATA_W-1:0]   A,
    input      [DATA_W-1:0]   B,
    input                     vld_in,
    output     [DATA_W*2-1:0] lcm_out,
    output     [DATA_W-1:0]   mcd_out,
    output reg                vld_out
);
    localparam [1:0] IDLE = 2'd0, CALC = 2'd1, FIN = 2'd2;
    reg [1:0]          state;
    reg [DATA_W-1:0]   x, y;
    reg [DATA_W*2-1:0] prod;
    reg [DATA_W*2-1:0] lcm_r;
    reg [DATA_W-1:0]   gcd_r;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE; vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                IDLE: if (vld_in) begin
                    x <= A; y <= B; prod <= A * B; state <= CALC;
                end
                CALC: begin
                    if (x == y)     state <= FIN;
                    else if (x > y) x <= x - y;
                    else            y <= y - x;
                end
                default: begin
                    gcd_r   <= x;
                    lcm_r   <= prod / x;
                    vld_out <= 1'b1;
                    state   <= IDLE;
                end
            endcase
        end
    end
    assign mcd_out = vld_out ? gcd_r : {DATA_W{1'bx}};
    assign lcm_out = vld_out ? lcm_r : {2*DATA_W{1'bx}};
endmodule
