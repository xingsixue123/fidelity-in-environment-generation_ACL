module RefModule #(parameter DATA_W=8) (
    input clk, input rst_n, input [DATA_W-1:0] A, input [DATA_W-1:0] B, input vld_in,
    output reg [15:0] lcm_out, output reg [DATA_W-1:0] mcd_out, output reg vld_out
);
localparam IDLE=2'd0, BUSY=2'd1, DONE=2'd2, PULSE=2'd3;
reg [1:0] state;
reg [DATA_W-1:0] a, b, gcd;
reg [15:0] product;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        state <= IDLE; a <= 8'd0; b <= 8'd0; gcd <= 8'd0; product <= 16'd0;
        lcm_out <= 16'd0; mcd_out <= 8'd0; vld_out <= 1'b0;
    end else begin
        vld_out <= 1'b0;
        case (state)
            IDLE: if (vld_in) begin
                a <= A; b <= B; gcd <= A; product <= A * B; state <= BUSY;
            end
            BUSY: begin
                if (a > b) a <= a - b;
                else if (b > a) b <= b - a;
                else begin
                    gcd <= a; state <= DONE;
                end
            end
            DONE: begin
                lcm_out <= product / gcd;
                mcd_out <= gcd;
                vld_out <= 1'b1;
                state <= PULSE;
            end
            default: state <= IDLE;
        endcase
    end
end
endmodule
