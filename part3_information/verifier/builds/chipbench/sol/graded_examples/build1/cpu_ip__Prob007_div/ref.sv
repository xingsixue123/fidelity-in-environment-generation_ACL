module RefModule(
    input clk, rst, signed_div_i,
    input [31:0] opdata1_i, opdata2_i,
    input start_i, annul_i,
    output reg [63:0] result_o,
    output reg ready_o
);
    localparam IDLE=2'd0, CALC=2'd1, DONE=2'd2;
    reg [1:0] state;
    reg [5:0] elapsed;
    reg [31:0] dividend_mag, divisor_mag;
    reg zero_divisor;
    wire [31:0] q_mag = zero_divisor ? 32'd0 : dividend_mag / divisor_mag;
    wire [31:0] r_mag = zero_divisor ? 32'd0 : dividend_mag % divisor_mag;
    wire negate_q = signed_div_i && (opdata1_i[31] ^ opdata2_i[31]);
    wire negate_r = signed_div_i && opdata1_i[31];
    always @(posedge clk) begin
        if (rst) begin
            state <= IDLE;
            elapsed <= 0;
            dividend_mag <= 0;
            divisor_mag <= 0;
            zero_divisor <= 0;
            result_o <= 0;
            ready_o <= 0;
        end else case(state)
            IDLE: begin
                ready_o <= 0;
                result_o <= 0;
                if (start_i && !annul_i) begin
                    state <= CALC;
                    elapsed <= 0;
                    dividend_mag <= (signed_div_i && opdata1_i[31]) ? -opdata1_i : opdata1_i;
                    divisor_mag <= (signed_div_i && opdata2_i[31]) ? -opdata2_i : opdata2_i;
                    zero_divisor <= (opdata2_i == 0);
                end
            end
            CALC: if (annul_i) begin
                state <= IDLE;
                ready_o <= 0;
                result_o <= 0;
            end else if (elapsed == (zero_divisor ? 6'd1 : 6'd33)) begin
                if (start_i) begin
                    state <= DONE;
                    ready_o <= 1;
                    result_o <= zero_divisor ? 64'd0 : {negate_r ? -r_mag : r_mag, negate_q ? -q_mag : q_mag};
                end else begin
                    state <= IDLE;
                    ready_o <= 0;
                    result_o <= 0;
                end
            end else elapsed <= elapsed + 1'b1;
            DONE: if (!start_i || annul_i) begin
                state <= IDLE;
                ready_o <= 0;
                result_o <= 0;
            end
            default: state <= IDLE;
        endcase
    end
endmodule
