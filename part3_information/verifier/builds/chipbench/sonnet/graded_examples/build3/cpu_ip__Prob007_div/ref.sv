// Reference model: shift/subtract style divider (behavioural, cycle accurate).
// Edge numbering: E0 = rising edge that samples start_i = 1 while idle; E<k> = k-th rising edge after E0.
//   non-zero divisor : ready_o rises at E34 (sign correction decided at E33)
//   zero divisor     : ready_o rises at E2, result 0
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
    reg [5:0]  cnt;       // number of edges processed since E0
    reg        zd;        // divisor was zero at E0
    reg [31:0] a_abs, b_abs;
    reg        neg_q, neg_r;
    reg [31:0] qa, ra;
    reg [31:0] q_fin, r_fin;
    integer    k;

    always @(posedge clk) begin
        if (rst) begin
            st       <= S_IDLE;
            ready_o  <= 1'b0;
            result_o <= 64'd0;
        end else begin
            case (st)
                S_IDLE: begin
                    if (start_i && !annul_i) begin
                        st  <= S_BUSY;
                        cnt <= 6'd0;
                        zd  <= (opdata2_i == 32'd0);
                        a_abs <= (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
                        b_abs <= (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;
                    end
                end
                S_BUSY: begin
                    if (annul_i) begin
                        st <= S_IDLE;
                    end else begin
                        k = cnt + 1;                      // index of the edge being processed
                        cnt <= cnt + 6'd1;
                        if (!zd && k == 1) begin
                            qa <= a_abs / b_abs;
                            ra <= a_abs % b_abs;
                        end
                        if (!zd && k == 33) begin         // signs follow the inputs at the edge before ready rises
                            neg_q <= signed_div_i && (opdata1_i[31] ^ opdata2_i[31]);
                            neg_r <= signed_div_i && opdata1_i[31];
                        end
                        if (k == (zd ? 2 : 34)) begin
                            if (start_i) begin
                                st       <= S_DONE;
                                ready_o  <= 1'b1;
                                if (zd) result_o <= 64'd0;
                                else begin
                                    q_fin = neg_q ? (~qa + 32'd1) : qa;
                                    r_fin = neg_r ? (~ra + 32'd1) : ra;
                                    result_o <= {r_fin, q_fin};
                                end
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
