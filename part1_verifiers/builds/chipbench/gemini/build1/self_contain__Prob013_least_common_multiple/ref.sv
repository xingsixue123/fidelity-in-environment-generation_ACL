module RefModule #(
    parameter DATA_W = 8
) (
    input  logic                 clk,
    input  logic                 rst_n,
    input  logic [DATA_W-1:0]    A,
    input  logic [DATA_W-1:0]    B,
    input  logic                 vld_in,
    output logic [2*DATA_W-1:0]  lcm_out,
    output logic [DATA_W-1:0]    mcd_out,
    output logic                 vld_out
);
    localparam logic [1:0] IDLE   = 2'd0;
    localparam logic [1:0] CALC   = 2'd1;
    localparam logic [1:0] FINISH = 2'd2;

    logic [1:0]          state;
    logic [DATA_W-1:0]   a_reg, b_reg;
    logic [2*DATA_W-1:0] prod;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state   <= IDLE;
            a_reg   <= '0;
            b_reg   <= '0;
            prod    <= '0;
            mcd_out <= '0;
            lcm_out <= '0;
            vld_out <= 1'b0;
        end else begin
            case (state)
                IDLE: begin
                    vld_out <= 1'b0;
                    if (vld_in) begin
                        a_reg <= A;
                        b_reg <= B;
                        prod  <= A * B;
                        state <= CALC;
                    end
                end
                CALC: begin
                    if (a_reg == b_reg) begin
                        mcd_out <= a_reg;
                        lcm_out <= prod / a_reg;
                        vld_out <= 1'b1;
                        state   <= FINISH;
                    end else if (a_reg > b_reg) begin
                        a_reg <= a_reg - b_reg;
                    end else begin
                        b_reg <= b_reg - a_reg;
                    end
                end
                FINISH: begin
                    vld_out <= 1'b0;
                    state   <= IDLE;
                end
                default: begin
                    vld_out <= 1'b0;
                    state   <= IDLE;
                end
            endcase
        end
    end
endmodule
