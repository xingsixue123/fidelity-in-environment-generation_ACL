module RefModule(
    input  wire        clk,
    input  wire        rst_n,
    input  wire [7:0]  A,
    input  wire [7:0]  B,
    input  wire        vld_in,
    output reg  [15:0] lcm_out,
    output reg  [7:0]  mcd_out,
    output reg         vld_out
);
    localparam [1:0] IDLE=2'd0, CALC=2'd1, FINISH=2'd2;
    reg [1:0] state;
    reg [7:0] x, y, a_orig, b_orig;
    reg [7:0] gcd_final;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE; x <= 8'd0; y <= 8'd0; a_orig <= 8'd0; b_orig <= 8'd0;
            gcd_final <= 8'd0; lcm_out <= 16'd0; mcd_out <= 8'd0; vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                IDLE: begin
                    if (vld_in) begin
                        x <= A; y <= B; a_orig <= A; b_orig <= B; state <= CALC;
                    end
                end
                CALC: begin
                    if (x == y) state <= FINISH;
                    else if (x == 8'd0 || y == 8'd0) state <= FINISH;
                    else if (x > y) x <= x - y;
                    else y <= y - x;
                end
                FINISH: begin
                    gcd_final = (x == 8'd0) ? y : ((y == 8'd0) ? x : x);
                    mcd_out <= gcd_final & 8'hff;
                    if (a_orig == 8'd0 || b_orig == 8'd0 || gcd_final == 8'd0)
                        lcm_out <= 16'd0;
                    else
                        lcm_out <= (a_orig / gcd_final) * b_orig;
                    vld_out <= 1'b1;
                    state <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
