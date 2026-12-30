module RefModule (
    input         clk,
    input         rst,
    input         signed_div_i,
    input  [31:0] opdata1_i,
    input  [31:0] opdata2_i,
    input         start_i,
    input         annul_i,
    output reg [63:0] result_o,
    output reg        ready_o
);

    localparam [1:0] DIV_FREE    = 2'b00;
    localparam [1:0] DIV_BY_ZERO = 2'b01;
    localparam [1:0] DIV_ON      = 2'b10;
    localparam [1:0] DIV_END     = 2'b11;

    reg [1:0]  state;
    reg [5:0]  cnt;
    reg [64:0] dividend;
    reg [31:0] divisor;

    wire [32:0] div_temp = {1'b0, dividend[63:32]} - {1'b0, divisor};
    wire [31:0] temp_op1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
    wire [31:0] temp_op2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;

    always @(posedge clk) begin
        if (rst == 1'b1) begin
            state    <= DIV_FREE;
            ready_o  <= 1'b0;
            result_o <= 64'd0;
            cnt      <= 6'd0;
            dividend <= 65'd0;
            divisor  <= 32'd0;
        end else begin
            case (state)
                DIV_FREE: begin
                    if (start_i == 1'b1 && annul_i == 1'b0) begin
                        if (opdata2_i == 32'd0) begin
                            state <= DIV_BY_ZERO;
                        end else begin
                            state    <= DIV_ON;
                            cnt      <= 6'd0;
                            dividend <= {32'd0, temp_op1, 1'b0};
                            divisor  <= temp_op2;
                        end
                    end else begin
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
                    end
                end

                DIV_BY_ZERO: begin
                    dividend <= 65'd0;
                    state    <= DIV_END;
                end

                DIV_ON: begin
                    if (annul_i == 1'b0) begin
                        if (cnt != 6'b100000) begin
                            if (div_temp[32] == 1'b1) begin
                                dividend <= {dividend[63:0], 1'b0};
                            end else begin
                                dividend <= {div_temp[31:0], dividend[31:0], 1'b1};
                            end
                            cnt <= cnt + 6'd1;
                        end else begin
                            if (signed_div_i && (opdata1_i[31] ^ opdata2_i[31])) begin
                                dividend[31:0] <= (~dividend[31:0] + 32'd1);
                            end
                            if (signed_div_i && opdata1_i[31]) begin
                                dividend[64:33] <= (~dividend[64:33] + 32'd1);
                            end
                            state <= DIV_END;
                            cnt   <= 6'd0;
                        end
                    end else begin
                        state <= DIV_FREE;
                        cnt   <= 6'd0;
                    end
                end

                DIV_END: begin
                    result_o <= {dividend[64:33], dividend[31:0]};
                    ready_o  <= 1'b1;
                    if (start_i == 1'b0) begin
                        state    <= DIV_FREE;
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
                    end
                end
            endcase
        end
    end

endmodule
