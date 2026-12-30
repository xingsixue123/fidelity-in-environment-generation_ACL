module RefModule (
    input  wire        clk,
    input  wire        rst,
    input  wire        signed_div_i,
    input  wire [31:0] opdata1_i,
    input  wire [31:0] opdata2_i,
    input  wire        start_i,
    input  wire        annul_i,
    output reg  [63:0] result_o,
    output reg         ready_o
);
    localparam [1:0] IDLE = 2'd0, BUSY = 2'd1, HOLD = 2'd2;

    reg [1:0]  state;
    reg [5:0]  cnt;
    reg [31:0] dividend_shift;
    reg [31:0] divisor_reg;
    reg [32:0] rem;
    reg [31:0] quot;
    reg        zero_div;
    reg        end_signed;
    reg        end_sign1, end_sign2;
    wire [31:0] abs1 = opdata1_i[31] ? (~opdata1_i + 32'd1) : opdata1_i;
    wire [31:0] abs2 = opdata2_i[31] ? (~opdata2_i + 32'd1) : opdata2_i;
    wire [31:0] quot_final = (end_signed && (end_sign1 ^ end_sign2)) ? (~quot + 32'd1) : quot;
    wire [31:0] rem_final  = (end_signed && end_sign1) ? (~rem[31:0] + 32'd1) : rem[31:0];

    always @(posedge clk) begin
        if (rst) begin
            state <= IDLE;
            cnt <= 6'd0;
            dividend_shift <= 32'd0;
            divisor_reg <= 32'd0;
            rem <= 33'd0;
            quot <= 32'd0;
            zero_div <= 1'b0;
            end_signed <= 1'b0;
            end_sign1 <= 1'b0;
            end_sign2 <= 1'b0;
            result_o <= 64'd0;
            ready_o <= 1'b0;
        end else begin
            case (state)
                IDLE: begin
                    ready_o <= 1'b0;
                    result_o <= 64'd0;
                    if (start_i) begin
                        dividend_shift <= signed_div_i ? abs1 : opdata1_i;
                        divisor_reg <= signed_div_i ? abs2 : opdata2_i;
                        zero_div <= ((signed_div_i ? abs2 : opdata2_i) == 32'd0);
                        rem <= 33'd0;
                        quot <= 32'd0;
                        cnt <= 6'd0;
                        state <= BUSY;
                    end
                end
                BUSY: begin
                    if (annul_i) begin
                        state <= IDLE;
                        ready_o <= 1'b0;
                        result_o <= 64'd0;
                        cnt <= 6'd0;
                    end else if (zero_div) begin
                        if (cnt == 6'd1) begin
                            if (start_i) begin
                                result_o <= 64'd0;
                                ready_o <= 1'b1;
                                state <= HOLD;
                            end else begin
                                result_o <= 64'd0;
                                ready_o <= 1'b0;
                                state <= IDLE;
                            end
                            cnt <= 6'd0;
                        end else begin
                            cnt <= cnt + 6'd1;
                        end
                    end else if (cnt < 6'd32) begin
                        if ({rem[31:0], dividend_shift[31]} >= {1'b0, divisor_reg}) begin
                            rem <= {rem[31:0], dividend_shift[31]} - {1'b0, divisor_reg};
                            quot <= {quot[30:0], 1'b1};
                        end else begin
                            rem <= {rem[31:0], dividend_shift[31]};
                            quot <= {quot[30:0], 1'b0};
                        end
                        dividend_shift <= {dividend_shift[30:0], 1'b0};
                        cnt <= cnt + 6'd1;
                    end else if (cnt == 6'd32) begin
                        end_signed <= signed_div_i;
                        end_sign1 <= opdata1_i[31];
                        end_sign2 <= opdata2_i[31];
                        cnt <= cnt + 6'd1;
                    end else begin
                        cnt <= 6'd0;
                        if (start_i) begin
                            result_o <= {rem_final, quot_final};
                            ready_o <= 1'b1;
                            state <= HOLD;
                        end else begin
                            result_o <= 64'd0;
                            ready_o <= 1'b0;
                            state <= IDLE;
                        end
                    end
                end
                HOLD: begin
                    if (start_i) begin
                        ready_o <= 1'b1;
                    end else begin
                        ready_o <= 1'b0;
                        result_o <= 64'd0;
                        state <= IDLE;
                    end
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
