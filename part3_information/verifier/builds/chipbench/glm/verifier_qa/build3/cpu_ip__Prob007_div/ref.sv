module RefModule(input clk, rst, signed_div_i,
    input logic [31:0] opdata1_i, opdata2_i, input start_i, annul_i,
    output logic [63:0] result_o, output logic ready_o);
    typedef enum logic [1:0] {IDLE,DIV,READY} state_t;
    state_t state;
    logic [5:0] count;
    logic [31:0] dividend, divisor, quotient, remainder;
    logic start_signed, divisor_zero;
    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            state <= IDLE; count <= 0; ready_o <= 0; result_o <= 0;
            dividend <= 0; divisor <= 0; quotient <= 0; remainder <= 0;
            start_signed <= 0; divisor_zero <= 0;
        end else begin
            ready_o <= 0;
            case (state)
                IDLE: if (start_i) begin
                    state <= DIV; count <= 0; ready_o <= 0; result_o <= 0;
                    start_signed <= signed_div_i;
                    dividend <= signed_div_i && opdata1_i[31] ? (~opdata1_i + 1) : opdata1_i;
                    divisor <= signed_div_i && opdata2_i[31] ? (~opdata2_i + 1) : opdata2_i;
                    divisor_zero <= (opdata2_i == 0);
                end
                DIV: begin
                    if (annul_i) begin
                        state <= IDLE; count <= 0; result_o <= 0; ready_o <= 0;
                    end else if (count == 33) begin
                        if (start_i) begin
                            state <= READY; ready_o <= 1;
                            if (divisor_zero) result_o <= 0;
                            else begin
                                quotient <= dividend / divisor;
                                remainder <= dividend % divisor;
                                result_o <= {(start_signed && opdata1_i[31] ? (~{32'd0,dividend % divisor} + 64'sd1) : {32'd0,dividend % divisor}),
                                             (start_signed && (opdata1_i[31] ^ opdata2_i[31]) ? (~{32'd0,dividend / divisor} + 64'sd1) : {32'd0,dividend / divisor})};
                            end
                        end else begin state <= IDLE; count <= 0; result_o <= 0; end
                    end else if (divisor_zero && count == 1) begin
                        if (start_i) begin state <= READY; ready_o <= 1; result_o <= 0; end
                        else begin state <= IDLE; count <= 0; result_o <= 0; end
                    end else count <= count + 1;
                end
                READY: begin
                    if (!start_i) begin
                        state <= IDLE; count <= 0; ready_o <= 0; result_o <= 0;
                    end else begin ready_o <= 1; end
                end
            endcase
        end
    end
endmodule
