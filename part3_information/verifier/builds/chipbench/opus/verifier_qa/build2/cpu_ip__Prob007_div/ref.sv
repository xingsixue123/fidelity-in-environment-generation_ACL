`default_nettype wire
module RefModule (
    input             clk,
    input             rst,
    input             signed_div_i,
    input      [31:0] opdata1_i,
    input      [31:0] opdata2_i,
    input             start_i,
    input             annul_i,
    output reg [63:0] result_o,
    output reg        ready_o
);
    localparam [1:0] S_FREE = 2'd0, S_BYZERO = 2'd1, S_ON = 2'd2, S_END = 2'd3;

    reg [1:0]  state;
    reg [5:0]  cnt;
    reg [64:0] dividend;   // [64:33] remainder, [31:0] quotient
    reg [31:0] divisor;

    wire [32:0] div_temp = {1'b0, dividend[63:32]} - {1'b0, divisor};
    // operand magnitudes (sampled at the start edge)
    wire [31:0] mag1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
    wire [31:0] mag2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;

    always @(posedge clk) begin
        if (rst) begin
            state    <= S_FREE;
            ready_o  <= 1'b0;
            result_o <= 64'd0;
        end else begin
            case (state)
                S_FREE: begin
                    ready_o  <= 1'b0;
                    result_o <= 64'd0;
                    if (start_i && !annul_i) begin
                        if (opdata2_i == 32'd0) begin
                            state <= S_BYZERO;
                        end else begin
                            state    <= S_ON;
                            cnt      <= 6'd0;
                            dividend <= {32'd0, mag1, 1'b0};
                            divisor  <= mag2;
                        end
                    end
                end
                S_BYZERO: begin
                    dividend <= 65'd0;
                    state    <= S_END;
                end
                S_ON: begin
                    if (!annul_i) begin
                        if (cnt != 6'd32) begin
                            if (div_temp[32]) dividend <= {dividend[63:0], 1'b0};
                            else              dividend <= {div_temp[31:0], dividend[31:0], 1'b1};
                            cnt <= cnt + 6'd1;
                        end else begin
                            // signs from the inputs at the edge before ready_o rises
                            if (signed_div_i && (opdata1_i[31] ^ opdata2_i[31]))
                                dividend[31:0] <= ~dividend[31:0] + 32'd1;
                            if (signed_div_i && opdata1_i[31])
                                dividend[64:33] <= ~dividend[64:33] + 32'd1;
                            state <= S_END;
                            cnt   <= 6'd0;
                        end
                    end else begin
                        state <= S_FREE;   // annulled: back to idle, outputs stay 0
                    end
                end
                default: begin // S_END
                    if (start_i) begin
                        result_o <= {dividend[64:33], dividend[31:0]};
                        ready_o  <= 1'b1;
                    end else begin
                        state    <= S_FREE;
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
                    end
                end
            endcase
        end
    end
endmodule
