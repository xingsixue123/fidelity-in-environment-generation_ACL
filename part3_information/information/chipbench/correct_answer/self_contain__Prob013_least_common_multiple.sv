module TopModule (
    input             clk,
    input             rst_n,
    input      [7:0]  A,
    input      [7:0]  B,
    input             vld_in,
    output reg [15:0] lcm_out,
    output reg [7:0]  mcd_out,
    output reg        vld_out
);
    localparam [1:0] IDLE = 2'd0, RUN = 2'd1, FIN = 2'd2;

    reg [1:0]  st;
    reg [7:0]  a, b;     // subtractive GCD registers
    reg [15:0] prod;     // A*B, latched at start

    // GCD result: the converged value (or the non-zero operand if one is zero)
    wire [7:0] g = (a == 8'd0) ? b : a;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st      <= IDLE;
            a       <= 8'd0;
            b       <= 8'd0;
            prod    <= 16'd0;
            lcm_out <= 16'd0;
            mcd_out <= 8'd0;
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (st)
                IDLE: begin
                    if (vld_in) begin
                        a    <= A;
                        b    <= B;
                        prod <= A * B;
                        st   <= RUN;
                    end
                end
                RUN: begin
                    if (a == b || a == 8'd0 || b == 8'd0)
                        st <= FIN;
                    else if (a > b)
                        a <= a - b;
                    else
                        b <= b - a;
                end
                FIN: begin
                    mcd_out <= g;
                    lcm_out <= (g == 8'd0) ? 16'd0 : (prod / g);
                    vld_out <= 1'b1;
                    st      <= IDLE;
                end
                default: st <= IDLE;
            endcase
        end
    end
endmodule
