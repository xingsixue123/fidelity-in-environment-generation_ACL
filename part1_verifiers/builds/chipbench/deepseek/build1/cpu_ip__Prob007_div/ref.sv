module RefModule(
    input  clk,
    input  rst,
    input  signed_div_i,
    input  [31:0] opdata1_i,
    input  [31:0] opdata2_i,
    input  start_i,
    input  annul_i,
    output reg [63:0] result_o,
    output reg ready_o
);
    localparam [1:0] IDLE=2'd0, BUSY=2'd1, READY=2'd2;
    reg [1:0] state;
    reg [31:0] op2_r;
    reg [63:0] result_hold;
    reg [6:0] cnt;

    function [63:0] divcalc;
        input [31:0] a;
        input [31:0] b;
        input is_signed;
        reg [31:0] q, r;
        begin
            if (b == 32'd0) begin
                divcalc = 64'd0;
            end else if (is_signed) begin
                q = $signed(a) / $signed(b);
                r = $signed(a) % $signed(b);
                divcalc = {r, q};
            end else begin
                q = a / b;
                r = a % b;
                divcalc = {r, q};
            end
        end
    endfunction

    always @(posedge clk or posedge rst) begin
        if (rst) begin
            state <= IDLE;
            op2_r <= 32'd0;
            result_hold <= 64'd0;
            result_o <= 64'd0;
            ready_o <= 1'b0;
            cnt <= 7'd0;
        end else begin
            case (state)
                IDLE: begin
                    if (start_i) begin
                        op2_r <= opdata2_i;
                        result_hold <= divcalc(opdata1_i, opdata2_i, signed_div_i);
                        cnt <= 7'd0;
                        state <= BUSY;
                        ready_o <= 1'b0;
                        result_o <= 64'd0;
                    end
                end
                BUSY: begin
                    if (annul_i) begin
                        state <= IDLE;
                        ready_o <= 1'b0;
                        result_o <= 64'd0;
                        cnt <= 7'd0;
                    end else if ((op2_r == 32'd0 && cnt == 7'd1) ||
                                 (op2_r != 32'd0 && cnt == 7'd33)) begin
                        cnt <= 7'd0;
                        if (start_i) begin
                            state <= READY;
                            ready_o <= 1'b1;
                            result_o <= result_hold;
                        end else begin
                            state <= IDLE;
                            ready_o <= 1'b0;
                            result_o <= 64'd0;
                        end
                    end else begin
                        cnt <= cnt + 7'd1;
                    end
                end
                READY: begin
                    if (!start_i) begin
                        state <= IDLE;
                        ready_o <= 1'b0;
                        result_o <= 64'd0;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
