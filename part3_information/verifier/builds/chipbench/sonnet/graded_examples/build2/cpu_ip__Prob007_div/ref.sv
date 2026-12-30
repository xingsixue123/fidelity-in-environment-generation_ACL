// Reference: 32-bit signed/unsigned divider, ready_o rises on the 34th edge after the start edge
// (2nd edge for divide by zero), result_o = {remainder, quotient}, 0 whenever ready_o = 0.
// Synchronous active-high reset. Operands are captured on the start edge; the result signs are taken from
// signed_div_i/opdata1_i/opdata2_i on the edge before ready_o rises (as stated in the prompt).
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
    localparam [1:0] S_IDLE = 2'd0, S_BUSY = 2'd1, S_DONE = 2'd2;

    reg [1:0]  st;
    reg [5:0]  cnt;        // index of the next edge after the start edge (1 = first edge after start edge)
    reg        zdiv;       // divisor was zero at the start edge
    reg [31:0] qmag, rmag; // magnitudes
    reg [31:0] qfin, rfin; // sign-corrected values (computed on the edge before ready)

    wire [31:0] a_abs = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
    wire [31:0] b_abs = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;
    wire [5:0]  last  = zdiv ? 6'd2 : 6'd34;   // edge on which ready_o rises

    always @(posedge clk) begin
        if (rst) begin
            st       <= S_IDLE;
            cnt      <= 6'd0;
            zdiv     <= 1'b0;
            qmag     <= 32'd0;
            rmag     <= 32'd0;
            qfin     <= 32'd0;
            rfin     <= 32'd0;
            ready_o  <= 1'b0;
            result_o <= 64'd0;
        end else begin
            case (st)
                S_IDLE: begin
                    ready_o  <= 1'b0;
                    result_o <= 64'd0;
                    if (start_i && !annul_i) begin
                        st   <= S_BUSY;
                        cnt  <= 6'd1;
                        zdiv <= (opdata2_i == 32'd0);
                        if (opdata2_i == 32'd0) begin
                            qmag <= 32'd0;
                            rmag <= 32'd0;
                        end else begin
                            qmag <= a_abs / b_abs;
                            rmag <= a_abs % b_abs;
                        end
                    end
                end
                S_BUSY: begin
                    if (annul_i) begin
                        st <= S_IDLE;
                    end else begin
                        cnt <= cnt + 6'd1;
                        if (cnt == last - 6'd1) begin
                            // edge before ready_o rises: apply result signs
                            qfin <= (!zdiv && signed_div_i && (opdata1_i[31] ^ opdata2_i[31])) ? (~qmag + 32'd1) : qmag;
                            rfin <= (!zdiv && signed_div_i && opdata1_i[31]) ? (~rmag + 32'd1) : rmag;
                        end
                        if (cnt == last) begin
                            if (start_i) begin
                                st       <= S_DONE;
                                ready_o  <= 1'b1;
                                result_o <= {rfin, qfin};
                            end else begin
                                st <= S_IDLE;
                            end
                        end
                    end
                end
                S_DONE: begin
                    if (!start_i) begin
                        st       <= S_IDLE;
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
                    end
                end
                default: st <= S_IDLE;
            endcase
        end
    end
endmodule
