// Reference model: 32-bit divider, cycle-accurate to the specification.
//  E0  = rising edge that samples start_i=1 while idle: operand magnitudes are taken here.
//  E33 (E1 for a zero divisor): result signs are taken from signed_div_i/opdata1_i/opdata2_i.
//  E34 (E2 for a zero divisor): result appears (ready_o=1) if start_i=1, otherwise it is discarded.
//  ready_o/result_o hold while start_i=1 and clear at the first edge that samples start_i=0.
//  annul_i at E1..E33 aborts the division. rst (synchronous, active high) returns to idle.
module RefModule (
    input             clk,
    input             rst,
    input             signed_div_i,
    input      [31:0] opdata1_i,
    input      [31:0] opdata2_i,
    input             start_i,
    input             annul_i,
    output     [63:0] result_o,
    output            ready_o
);
    localparam [1:0] S_IDLE = 2'd0, S_CALC = 2'd1, S_RDY = 2'd2;
    reg [1:0]  st;
    reg [5:0]  k, target;
    reg [31:0] q, r;
    reg        neg_q, neg_r;
    reg [63:0] res;

    wire [31:0] mag1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
    wire [31:0] mag2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;

    always @(posedge clk) begin
        if (rst) begin
            st  <= S_IDLE;
            res <= 64'd0;
        end else begin
            case (st)
                S_IDLE: if (start_i) begin
                    st     <= S_CALC;
                    k      <= 6'd1;
                    target <= (opdata2_i == 32'd0) ? 6'd2 : 6'd34;
                    q      <= (mag2 == 32'd0) ? 32'd0 : mag1 / mag2;
                    r      <= (mag2 == 32'd0) ? 32'd0 : mag1 % mag2;
                end
                S_CALC: begin
                    if (annul_i)
                        st <= S_IDLE;
                    else begin
                        if (k == target - 6'd1) begin
                            neg_q <= signed_div_i && (opdata1_i[31] ^ opdata2_i[31]);
                            neg_r <= signed_div_i && opdata1_i[31];
                        end
                        if (k == target) begin
                            if (start_i) begin
                                st  <= S_RDY;
                                res <= { neg_r ? (~r + 32'd1) : r, neg_q ? (~q + 32'd1) : q };
                            end else
                                st <= S_IDLE;
                        end
                        k <= k + 6'd1;
                    end
                end
                S_RDY: if (!start_i) st <= S_IDLE;
                default: st <= S_IDLE;
            endcase
        end
    end

    assign ready_o  = (st == S_RDY);
    assign result_o = (st == S_RDY) ? res : 64'd0;
endmodule
