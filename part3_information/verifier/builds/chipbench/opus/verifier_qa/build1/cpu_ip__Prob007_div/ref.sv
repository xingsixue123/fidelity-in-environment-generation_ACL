// Reference: multi-cycle 32-bit divider.
//  - the edge E0 that samples start_i=1 (annul_i=0) while idle starts a division; operand magnitudes
//    (using signed_div_i at E0) and the divide-by-zero check are taken at E0;
//  - edges E1..E32 are the 32 shift/subtract steps, at E33 the signs are fixed using signed_div_i,
//    opdata1_i, opdata2_i sampled at E33, at E34 ready_o rises (if start_i=1 at E34, else discard);
//  - divide by zero: ready_o rises at E2 with result 0;
//  - annul_i=1 at any of E1..E33 abandons the division (back to idle, outputs stay 0);
//  - ready_o/result_o hold while start_i=1 and clear at the first edge sampling start_i=0.
//  Synchronous reset.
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
    localparam S_FREE = 2'd0, S_ZERO = 2'd1, S_ON = 2'd2, S_END = 2'd3;
    reg [1:0]  state;
    reg [5:0]  cnt;
    reg [31:0] q, r;
    reg [31:0] m1, m2;

    always @(posedge clk) begin
        if (rst) begin
            state    <= S_FREE;
            ready_o  <= 1'b0;
            result_o <= 64'h0;
        end else begin
            case (state)
                S_FREE: begin
                    ready_o  <= 1'b0;
                    result_o <= 64'h0;
                    if (start_i && !annul_i) begin
                        if (opdata2_i == 32'h0) begin
                            state <= S_ZERO;
                        end else begin
                            m1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
                            m2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;
                            q     <= m1 / m2;
                            r     <= m1 % m2;
                            cnt   <= 6'd0;
                            state <= S_ON;
                        end
                    end
                end
                S_ZERO: begin
                    q     <= 32'h0;
                    r     <= 32'h0;
                    state <= S_END;
                end
                S_ON: begin
                    if (annul_i) begin
                        state <= S_FREE;
                    end else if (cnt != 6'd32) begin
                        cnt <= cnt + 6'd1;
                    end else begin
                        if (signed_div_i && (opdata1_i[31] ^ opdata2_i[31])) q <= ~q + 32'd1;
                        if (signed_div_i && opdata1_i[31])                   r <= ~r + 32'd1;
                        state <= S_END;
                    end
                end
                S_END: begin
                    if (start_i) begin
                        ready_o  <= 1'b1;
                        result_o <= {r, q};
                    end else begin
                        ready_o  <= 1'b0;
                        result_o <= 64'h0;
                        state    <= S_FREE;
                    end
                end
            endcase
        end
    end
endmodule
