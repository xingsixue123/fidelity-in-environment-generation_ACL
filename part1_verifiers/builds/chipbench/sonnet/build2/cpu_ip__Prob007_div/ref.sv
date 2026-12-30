// Reference division unit.
// Timeline (E_s = clock edge that samples start_i=1 while idle):
//   divisor == 0 : E_s -> ZERO, E_s+1 -> END, E_s+2: ready_o=1, result_o=0 (if start_i=1 at that edge)
//   divisor != 0 : E_s -> ON(cnt=0), E_s+1..E_s+32: 32 shift/subtract steps, E_s+33: sign correction (uses live
//                  signed_div_i/opdata1_i/opdata2_i) -> END, E_s+34: ready_o=1, result_o={rem,quot} (if start_i=1)
//   in END: start_i=0 at the edge -> idle, ready_o=0, result_o=0 (while start_i stays 1 ready/result hold).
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
    localparam [1:0] S_FREE = 2'd0, S_ZERO = 2'd1, S_ON = 2'd2, S_END = 2'd3;
    reg [1:0]  state;
    reg [5:0]  cnt;
    reg [31:0] mag1, mag2;      // magnitudes captured when the division starts
    reg [31:0] quo, rem;        // final signed results
    reg [31:0] uq, ur;
    reg        neg_q, neg_r;

    always @(posedge clk) begin
        if (rst) begin
            state    <= S_FREE;
            cnt      <= 6'd0;
            ready_o  <= 1'b0;
            result_o <= 64'd0;
        end else begin
            case (state)
                S_FREE: begin
                    ready_o  <= 1'b0;
                    result_o <= 64'd0;
                    if (start_i && !annul_i) begin
                        if (opdata2_i == 32'd0) begin
                            state <= S_ZERO;
                        end else begin
                            state <= S_ON;
                            cnt   <= 6'd0;
                            mag1  <= (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
                            mag2  <= (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;
                        end
                    end
                end
                S_ZERO: begin
                    quo   <= 32'd0;
                    rem   <= 32'd0;
                    state <= S_END;
                end
                S_ON: begin
                    if (annul_i) begin
                        state <= S_FREE;
                    end else if (cnt != 6'd32) begin
                        cnt <= cnt + 6'd1;          // 32 steps of the shift/subtract algorithm
                    end else begin
                        uq = mag1 / mag2;
                        ur = mag1 % mag2;
                        neg_q = signed_div_i && (opdata1_i[31] ^ opdata2_i[31]);
                        neg_r = signed_div_i && opdata1_i[31];
                        quo   <= neg_q ? (~uq + 32'd1) : uq;
                        rem   <= neg_r ? (~ur + 32'd1) : ur;
                        state <= S_END;
                        cnt   <= 6'd0;
                    end
                end
                S_END: begin
                    if (start_i) begin
                        ready_o  <= 1'b1;
                        result_o <= {rem, quo};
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
