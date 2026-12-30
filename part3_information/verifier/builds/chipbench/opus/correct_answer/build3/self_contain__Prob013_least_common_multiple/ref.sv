// Reference model: LCM / GCD of two 8-bit unsigned numbers (operands 1..255 in the testbench).
// IDLE --vld_in--> load A, B (A*B kept) --> one subtraction a-b or b-a per cycle until a == b
// --> one dedicated Finish cycle: mcd_out = gcd, lcm_out = A*B/gcd latched, vld_out pulsed for that one cycle.
// Reset active low (asynchronous here; the testbench does not depend on it).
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
    localparam [1:0] S_IDLE = 2'd0, S_RUN = 2'd1, S_FIN = 2'd2;
    reg [1:0]  st;
    reg [7:0]  a, b;
    reg [15:0] prod;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st <= S_IDLE; a <= 8'd0; b <= 8'd0; prod <= 16'd0;
            lcm_out <= 16'd0; mcd_out <= 8'd0; vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (st)
                S_IDLE: if (vld_in) begin a <= A; b <= B; prod <= A * B; st <= S_RUN; end
                S_RUN: begin
                    if (a == b || a == 8'd0 || b == 8'd0) st <= S_FIN;
                    else if (a > b) a <= a - b;
                    else            b <= b - a;
                end
                S_FIN: begin
                    mcd_out <= (a == 8'd0) ? b : a;
                    lcm_out <= ((a == 8'd0) ? b : a) == 8'd0 ? 16'd0 : prod / ((a == 8'd0) ? b : a);
                    vld_out <= 1'b1;
                    st      <= S_IDLE;
                end
                default: st <= S_IDLE;
            endcase
        end
    end
endmodule
