// Reference model: OpenMIPS-style multi-cycle restoring divider.
//  edge E0 (start_i=1 while idle, annul_i=0): operands captured (magnitudes for signed division)
//  E1..E32: 32 shift/subtract steps; E33: sign fix-up using signed_div_i/opdata*_i at E33
//  E34: ready_o=1 with {remainder, quotient} (if start_i=0 at E34 the result is dropped)
//  divisor 0: E1 -> E2 ready_o=1 with result 0.
//  annul_i=1 while calculating -> back to idle. Synchronous active-high reset.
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
    reg [64:0] dividend;
    reg [31:0] divisor;
    reg [31:0] temp_op1, temp_op2;
    wire [32:0] div_temp = {1'b0, dividend[63:32]} - {1'b0, divisor};

    always @(posedge clk) begin
        if (rst) begin
            state    <= S_FREE;
            ready_o  <= 1'b0;
            result_o <= 64'h0;
        end else begin
            case (state)
                S_FREE: begin
                    if (start_i && !annul_i) begin
                        if (opdata2_i == 32'h0) begin
                            state <= S_BYZERO;
                        end else begin
                            state <= S_ON;
                            cnt   <= 6'd0;
                            temp_op1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
                            temp_op2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;
                            dividend <= {32'h0, temp_op1, 1'b0};
                            divisor  <= temp_op2;
                        end
                    end else begin
                        ready_o  <= 1'b0;
                        result_o <= 64'h0;
                    end
                end
                S_BYZERO: begin
                    dividend <= 65'h0;
                    state    <= S_END;
                end
                S_ON: begin
                    if (!annul_i) begin
                        if (cnt != 6'd32) begin
                            if (div_temp[32]) dividend <= {dividend[63:0], 1'b0};
                            else              dividend <= {div_temp[31:0], dividend[31:0], 1'b1};
                            cnt <= cnt + 6'd1;
                        end else begin
                            // signs taken from the inputs at this edge (the edge before ready_o rises)
                            if (signed_div_i && (opdata1_i[31] ^ opdata2_i[31]))
                                dividend[31:0] <= ~dividend[31:0] + 32'd1;
                            if (signed_div_i && opdata1_i[31])
                                dividend[64:33] <= ~dividend[64:33] + 32'd1;
                            state <= S_END;
                            cnt   <= 6'd0;
                        end
                    end else begin
                        state <= S_FREE;
                    end
                end
                S_END: begin
                    result_o <= {dividend[64:33], dividend[31:0]};
                    ready_o  <= 1'b1;
                    if (!start_i) begin
                        state    <= S_FREE;
                        ready_o  <= 1'b0;
                        result_o <= 64'h0;
                    end
                end
            endcase
        end
    end
endmodule
