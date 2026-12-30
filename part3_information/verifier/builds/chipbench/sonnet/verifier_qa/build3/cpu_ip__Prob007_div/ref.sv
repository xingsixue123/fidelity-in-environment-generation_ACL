// Reference model: shift/subtract divider (classic DivFree / DivByZero / DivOn / DivEnd machine).
//  * synchronous reset (reset is only applied at start-up by the testbench)
//  * start edge E0 samples start_i=1 while idle: zero check and operand magnitudes (signed_div_i as sampled
//    at E0) are taken there.  E1..E32 do one shift/subtract step each, E33 applies the result signs using the
//    LIVE signed_div_i / opdata1_i / opdata2_i, E34 raises ready_o (if start_i=1 there) -> 34th edge.
//  * divisor == 0: E0 -> E1 (wait) -> E2 ready_o=1, result_o=0.
//  * start_i=0 at the edge where the result would appear discards it; ready_o/result_o return to 0 on the
//    first edge that samples start_i=0 while the result is held.
//  * annul_i=1 while dividing returns to idle.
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

    reg  [1:0]  state;
    reg  [5:0]  cnt;
    reg  [64:0] dividend;      // {remainder, working dividend/quotient, 1 bit}
    reg  [31:0] divisor;
    reg  [31:0] mag1, mag2;
    wire [32:0] div_temp = {1'b0, dividend[63:32]} - {1'b0, divisor};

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
                            state <= S_ON;
                            cnt   <= 6'd0;
                            mag1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
                            mag2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;
                            dividend <= {32'd0, mag1, 1'b0};
                            divisor  <= mag2;
                        end
                    end else begin
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
                    end
                end
                S_ZERO: begin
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
                            // result signs: live signed_div_i / opdata1_i / opdata2_i
                            if (signed_div_i && (opdata1_i[31] ^ opdata2_i[31]))
                                dividend[31:0] <= ~dividend[31:0] + 32'd1;
                            if (signed_div_i) begin
                                if (dividend[64])
                                    dividend[64:33] <= {32{1'bx}};   // reading-dependent corner: not graded
                                else if (opdata1_i[31])
                                    dividend[64:33] <= ~dividend[64:33] + 32'd1;
                            end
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
                        result_o <= 64'd0;
                    end
                end
            endcase
        end
    end
endmodule
