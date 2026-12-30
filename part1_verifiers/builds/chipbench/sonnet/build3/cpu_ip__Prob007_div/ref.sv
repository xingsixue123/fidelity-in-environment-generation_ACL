// Reference: iterative divider with the timing of the classic shift/subtract unit:
//   E0  : edge that samples start_i=1 while idle (operands captured here; divisor==0 -> zero path)
//   E1..E32 : calculation, E33 : signs applied (using signed_div_i/opdata1_i/opdata2_i AS THEY ARE AT E33)
//   E34 : result appears (ready_o=1) unless start_i==0 at E34 (discard -> idle).  Zero divisor: E2.
// The 32-step shift/subtract is replaced by a behavioural unsigned division on the captured magnitudes.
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
    localparam [1:0] S_FREE = 2'd0, S_ON = 2'd1, S_ZERO = 2'd2, S_END = 2'd3;

    reg [1:0]  state;
    reg [5:0]  cnt;
    reg [31:0] q_mag, r_mag;   // unsigned quotient/remainder of the captured magnitudes
    reg [31:0] q_fin, r_fin;   // results after sign handling
    reg [31:0] m1, m2;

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
                            state <= S_ZERO;
                        end else begin
                            m1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
                            m2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;
                            q_mag <= m1 / m2;
                            r_mag <= m1 % m2;
                            cnt   <= 6'd0;
                            state <= S_ON;
                        end
                    end else begin
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
                    end
                end
                S_ZERO: begin
                    q_fin <= 32'd0;
                    r_fin <= 32'd0;
                    state <= S_END;
                end
                S_ON: begin
                    if (!annul_i) begin
                        if (cnt != 6'd32) begin
                            cnt <= cnt + 6'd1;
                        end else begin
                            q_fin <= (signed_div_i && (opdata1_i[31] ^ opdata2_i[31])) ? (~q_mag + 32'd1) : q_mag;
                            r_fin <= (signed_div_i && (opdata1_i[31] ^ r_mag[31]))      ? (~r_mag + 32'd1) : r_mag;
                            state <= S_END;
                            cnt   <= 6'd0;
                        end
                    end else begin
                        state <= S_FREE;
                    end
                end
                S_END: begin
                    result_o <= {r_fin, q_fin};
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
