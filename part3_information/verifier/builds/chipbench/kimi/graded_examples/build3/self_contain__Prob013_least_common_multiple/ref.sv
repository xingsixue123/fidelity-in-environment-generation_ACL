module RefModule #(
    parameter DATA_W = 8
)(
    input  wire                clk,
    input  wire                rst_n,
    input  wire [DATA_W-1:0]   A,
    input  wire [DATA_W-1:0]   B,
    input  wire                vld_in,
    output reg  [2*DATA_W-1:0] lcm_out,
    output reg  [DATA_W-1:0]   mcd_out,
    output reg                 vld_out
);
    localparam [1:0] IDLE = 2'd0, RUN = 2'd1, FIN = 2'd2;

    reg [1:0]          state;
    reg [DATA_W-1:0]   a_r, b_r;
    reg [2*DATA_W-1:0] prod_r;      // A*B, divided by the GCD at the end

    wire [DATA_W-1:0] gcd_w = a_r | b_r;   // equals GCD once converged (or when one input is 0)

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state   <= IDLE;
            a_r     <= {DATA_W{1'b0}};
            b_r     <= {DATA_W{1'b0}};
            prod_r  <= {(2*DATA_W){1'b0}};
            lcm_out <= {(2*DATA_W){1'b0}};
            mcd_out <= {DATA_W{1'b0}};
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                IDLE: begin
                    if (vld_in) begin
                        a_r    <= A;
                        b_r    <= B;
                        prod_r <= {{DATA_W{1'b0}}, A} * {{DATA_W{1'b0}}, B};
                        state  <= RUN;
                    end
                end

                RUN: begin
                    // subtractive Euclid: stop when equal or when either operand is zero
                    if ((a_r == b_r) || (a_r == 0) || (b_r == 0))
                        state <= FIN;
                    else if (a_r > b_r)
                        a_r <= a_r - b_r;
                    else
                        b_r <= b_r - a_r;
                end

                FIN: begin
                    mcd_out <= gcd_w;
                    lcm_out <= (gcd_w == 0) ? {(2*DATA_W){1'b0}}
                                            : (prod_r / {{DATA_W{1'b0}}, gcd_w});
                    vld_out <= 1'b1;
                    state   <= IDLE;
                end

                default: state <= IDLE;
            endcase
        end
    end
endmodule
