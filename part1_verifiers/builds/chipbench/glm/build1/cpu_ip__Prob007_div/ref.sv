module RefModule(
    input  logic clk,
    input  logic rst,
    input  logic signed_div_i,
    input  logic [31:0] opdata1_i,
    input  logic [31:0] opdata2_i,
    input  logic start_i,
    input  logic annul_i,
    output logic [63:0] result_o,
    output logic ready_o
);
    localparam int IDLE=0, CAL=1, DONE=2;
    int state;
    int count;
    logic [31:0] operand1, operand2;

    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            state <= IDLE; count <= 0; result_o <= 0; ready_o <= 0;
            operand1 <= 0; operand2 <= 0;
        end else begin
            case (state)
                IDLE: begin
                    if (start_i && !annul_i) begin
                        count <= 0; ready_o <= 0; result_o <= 0;
                        if (opdata2_i == 0) state <= DONE;
                        else begin
                            state <= CAL;
                            operand1 <= opdata1_i;
                            operand2 <= opdata2_i;
                        end
                    end
                end
                CAL: begin
                    if (annul_i) begin
                        state <= IDLE; count <= 0; result_o <= 0; ready_o <= 0;
                    end else begin
                        count <= count + 1;
                        if (count == 32) begin
                            ready_o <= 1;
                            state <= DONE;
                            if (signed_div_i) begin
                                result_o <= {(-$signed(operand1)) % $signed(operand2),
                                             (($signed(operand1) < 0) ^ ($signed(operand2) < 0)) ? (-($signed(operand1) / $signed(operand2))) : ($signed(operand1) / $signed(operand2))};
                            end else begin
                                result_o <= {operand1 % operand2, operand1 / operand2};
                            end
                        end
                    end
                end
                DONE: begin
                    if (!start_i) begin state <= IDLE; ready_o <= 0; result_o <= 0; end
                    else if (count == 0) count <= 1;
                    else if (count == 1) ready_o <= 1;
                end
            endcase
        end
    end

endmodule
