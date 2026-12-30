`timescale 1ns/1ps
`default_nettype wire
// Reference model of the shift/subtract divider.
// Edge numbering: the edge that samples start_i=1 while idle is edge 0.
//   normal divisor : ready_o rises on edge 34  (edges 1..32 iterate, 33 sign correction, 34 result)
//   zero divisor   : ready_o rises on edge 2, result_o = 0
// At the "result edge" (34 / 2) start_i must be 1, otherwise the result is dropped and the unit is idle.
// ready_o/result_o then hold while start_i = 1 and clear on the first edge that samples start_i = 0.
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

    reg [1:0]  state;
    reg [5:0]  cnt;        // index of the next edge to be processed while busy
    reg        zero;       // divisor was zero when started
    reg [31:0] q_abs, r_abs;   // magnitudes of quotient / remainder
    reg [63:0] res;        // sign-corrected result, prepared on edge 33

    wire [31:0] op1_abs = (signed_div_i & opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
    wire [31:0] op2_abs = (signed_div_i & opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;
    // sign handling uses signed_div_i / opdata1_i / opdata2_i as seen on the edge before ready_o rises
    wire        neg_q = signed_div_i & (opdata1_i[31] ^ opdata2_i[31]);
    wire        neg_r = signed_div_i & opdata1_i[31];

    always @(posedge clk) begin
        if (rst) begin
            state    <= S_IDLE;
            cnt      <= 6'd0;
            zero     <= 1'b0;
            q_abs    <= 32'd0;
            r_abs    <= 32'd0;
            res      <= 64'd0;
            ready_o  <= 1'b0;
            result_o <= 64'd0;
        end else begin
            case (state)
                S_IDLE: begin
                    if (start_i && !annul_i) begin
                        state <= S_BUSY;
                        cnt   <= 6'd1;
                        zero  <= (opdata2_i == 32'd0);
                        if (opdata2_i == 32'd0) begin
                            q_abs <= 32'd0;
                            r_abs <= 32'd0;
                        end else begin
                            q_abs <= op1_abs / op2_abs;
                            r_abs <= op1_abs % op2_abs;
                        end
                    end
                end
                S_BUSY: begin
                    if (annul_i) begin
                        state <= S_IDLE;
                    end else begin
                        cnt <= cnt + 6'd1;
                        if (cnt == 6'd33)
                            res <= {neg_r ? (~r_abs + 32'd1) : r_abs,
                                    neg_q ? (~q_abs + 32'd1) : q_abs};
                        if (cnt == (zero ? 6'd2 : 6'd34)) begin
                            if (start_i) begin
                                state    <= S_DONE;
                                ready_o  <= 1'b1;
                                result_o <= zero ? 64'd0 : res;
                            end else begin
                                state <= S_IDLE;
                            end
                        end
                    end
                end
                S_DONE: begin
                    if (!start_i) begin
                        state    <= S_IDLE;
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
                    end
                end
                default: state <= S_IDLE;
            endcase
        end
    end
endmodule
