`timescale 1 ps/1 ps
// Reference: iterative (shift/subtract) 32-bit divider, OpenMIPS style.
//  edge E0  : idle, start_i=1 (annul_i=0) -> latch magnitudes; divisor 0 -> DIV_BY_ZERO
//  E1..E32  : one restoring-division step per edge
//  E33      : signs applied, using signed_div_i/opdata1_i/opdata2_i sampled at E33
//  E34      : ready_o=1, result_o={remainder,quotient} if start_i=1, else discard -> idle
//  divide by zero: E1 -> END, E2 -> ready_o=1 with result 0
//  ready/result hold while start_i=1, cleared on the first edge sampling start_i=0
//  annul_i=1 during the computation (E1..E33) -> idle. Synchronous active-high reset.
module RefModule (
    input  wire        clk,
    input  wire        rst,
    input  wire        signed_div_i,
    input  wire [31:0] opdata1_i,
    input  wire [31:0] opdata2_i,
    input  wire        start_i,
    input  wire        annul_i,
    output logic [63:0] result_o,
    output logic        ready_o
);
    localparam logic [1:0] S_FREE = 2'd0, S_BYZERO = 2'd1, S_ON = 2'd2, S_END = 2'd3;

    logic [1:0]  state;
    logic [5:0]  cnt;
    logic [64:0] dividend;
    logic [31:0] divisor;
    logic [32:0] div_temp;
    logic [31:0] mag1, mag2;

    assign div_temp = {1'b0, dividend[63:32]} - {1'b0, divisor};
    assign mag1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
    assign mag2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;

    always @(posedge clk) begin
        if (rst) begin
            state    <= S_FREE;
            ready_o  <= 1'b0;
            result_o <= 64'd0;
        end else begin
            case (state)
                S_FREE: begin
                    if (start_i && !annul_i) begin
                        if (opdata2_i == 32'd0) begin
                            state <= S_BYZERO;
                        end else begin
                            state    <= S_ON;
                            cnt      <= 6'd0;
                            dividend <= {32'd0, mag1, 1'b0};
                            divisor  <= mag2;
                        end
                    end else begin
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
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
                            if (signed_div_i && (opdata1_i[31] ^ opdata2_i[31]))
                                dividend[31:0] <= ~dividend[31:0] + 32'd1;
                            if (signed_div_i && (opdata1_i[31] ^ dividend[64]))
                                dividend[64:33] <= ~dividend[64:33] + 32'd1;
                            state <= S_END;
                            cnt   <= 6'd0;
                        end
                    end else begin
                        state <= S_FREE;
                    end
                end
                default: begin // S_END
                    result_o <= {dividend[64:33], dividend[31:0]};
                    ready_o  <= 1'b1;
                    if (!start_i) begin
                        state    <= S_FREE;
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
                    end
                end
            endcase
        end
    end
endmodule
