module RefModule #(
    parameter DATA_W = 8
)(
    input                     clk,
    input                     rst_n,
    input      [DATA_W-1:0]   A,
    input      [DATA_W-1:0]   B,
    input                     vld_in,
    output reg [2*DATA_W-1:0] lcm_out,
    output reg [DATA_W-1:0]   mcd_out,
    output reg                vld_out
);

    localparam [1:0] S_IDLE   = 2'd0;
    localparam [1:0] S_CALC   = 2'd1;
    localparam [1:0] S_FINISH = 2'd2;

    reg [1:0]          state;
    reg [DATA_W-1:0]   a_reg, b_reg;
    reg [2*DATA_W-1:0] prod;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state   <= S_IDLE;
            a_reg   <= '0;
            b_reg   <= '0;
            prod    <= '0;
            mcd_out <= '0;
            lcm_out <= '0;
            vld_out <= 1'b0;
        end else begin
            case (state)
                S_IDLE: begin
                    vld_out <= 1'b0;
                    if (vld_in) begin
                        a_reg <= A;
                        b_reg <= B;
                        prod  <= A * B;
                        state <= S_CALC;
                    end
                end
                S_CALC: begin
                    if (a_reg > b_reg) begin
                        a_reg <= a_reg - b_reg;
                    end else if (b_reg > a_reg) begin
                        b_reg <= b_reg - a_reg;
                    end else begin
                        mcd_out <= a_reg;
                        lcm_out <= prod / a_reg;
                        vld_out <= 1'b1;
                        state   <= S_FINISH;
                    end
                end
                S_FINISH: begin
                    vld_out <= 1'b0;
                    state   <= S_IDLE;
                end
                default: begin
                    state   <= S_IDLE;
                    vld_out <= 1'b0;
                end
            endcase
        end
    end

endmodule
