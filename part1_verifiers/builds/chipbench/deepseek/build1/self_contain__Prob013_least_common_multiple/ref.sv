module RefModule(
    input  clk,
    input  rst_n,
    input  [7:0] A,
    input  [7:0] B,
    input  vld_in,
    output [15:0] lcm_out,
    output [7:0] mcd_out,
    output vld_out
);
    localparam [1:0] IDLE=2'd0, CALC=2'd1, FINISH=2'd2;
    reg [1:0] state;
    reg [7:0] a, b;
    reg [15:0] prod;
    reg [15:0] lcm_r;
    reg [7:0] gcd_r;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE;
            a <= 8'd0; b <= 8'd0;
            prod <= 16'd0;
            lcm_r <= 16'd0;
            gcd_r <= 8'd0;
        end else begin
            case (state)
                IDLE: begin
                    if (vld_in) begin
                        a <= A;
                        b <= B;
                        prod <= {8'd0,A} * {8'd0,B};
                        state <= CALC;
                    end
                end
                CALC: begin
                    if (a == b) begin
                        gcd_r <= a;
                        if (a == 8'd0) lcm_r <= 16'd0;
                        else lcm_r <= prod / a;
                        state <= FINISH;
                    end else if (a > b) begin
                        a <= a - b;
                    end else begin
                        b <= b - a;
                    end
                end
                FINISH: begin
                    state <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
    assign mcd_out = gcd_r;
    assign lcm_out = lcm_r;
    assign vld_out = (state == FINISH);
endmodule
