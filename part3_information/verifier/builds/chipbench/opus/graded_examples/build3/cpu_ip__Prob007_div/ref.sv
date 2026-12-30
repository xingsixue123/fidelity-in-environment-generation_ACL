`default_nettype wire

// Reference model of the OpenMIPS-style sequential divider.
// Timing (E0 = rising edge that samples start_i = 1 while idle, annul_i = 0):
//   divisor != 0 : operand magnitudes latched at E0, 32 shift/subtract steps,
//                  signs applied at E33 from the inputs sampled at E33,
//                  ready_o/result_o rise at E34 if start_i = 1 at E34,
//                  otherwise the result is discarded and the unit is idle.
//   divisor == 0 : ready_o rises at E2 (if start_i = 1 at E2) with result_o = 0.
//   annul_i = 1 at E1..E33 of a calculation -> back to idle (no result).
//   ready_o/result_o hold while start_i = 1, cleared on the first edge with
//   start_i = 0; result_o = 0 whenever ready_o = 0. Synchronous active-high rst.
// Don't-care (X) windows:
//   - before the first reset;
//   - result_o of a division whose dividend magnitude is >= 2^31
//     (unsigned opdata1_i[31] = 1, or signed 0x80000000) with a non-zero divisor;
//   - situations the spec leaves open and the testbench never creates
//     (start_i & annul_i while idle, annul_i during a divide-by-zero wait,
//     annul_i with start_i = 1 on the result edge or while the result is held):
//     the state becomes X so any later behaviour is accepted until reset.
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
    localparam [1:0] S_IDLE = 2'd0, S_ZERO = 2'd1, S_CALC = 2'd2, S_DONE = 2'd3;

    reg [1:0]  state;
    reg [5:0]  cnt;           // rising edges processed since E0
    reg [31:0] mag1, mag2;    // operand magnitudes latched at E0
    reg [63:0] res;           // {remainder, quotient} after sign correction (E33)

    wire [31:0] abs1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
    wire [31:0] abs2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;

    reg [31:0] q, r;

    always @(posedge clk) begin
        if (rst === 1'b1) begin
            state    <= S_IDLE;
            ready_o  <= 1'b0;
            result_o <= 64'd0;
        end else if (rst !== 1'b0) begin
            state    <= 2'bxx;
            ready_o  <= 1'bx;
            result_o <= 64'hx;
        end else begin
            case (state)
                S_IDLE: begin
                    ready_o  <= 1'b0;
                    result_o <= 64'd0;
                    if (start_i && annul_i) begin
                        state    <= 2'bxx;                    // undefined, never stimulated
                        ready_o  <= 1'bx;
                        result_o <= 64'hx;
                    end else if (start_i) begin
                        cnt  <= 6'd0;
                        mag1 <= abs1;
                        mag2 <= abs2;
                        state <= (opdata2_i == 32'd0) ? S_ZERO : S_CALC;
                    end
                end
                S_ZERO: begin                                 // edges E1, E2
                    if (annul_i) begin                        // undefined, never stimulated
                        state    <= 2'bxx;
                        ready_o  <= 1'bx;
                        result_o <= 64'hx;
                    end else begin
                        cnt <= cnt + 6'd1;
                        if (cnt == 6'd1) begin                // E2
                            if (start_i) begin
                                state    <= S_DONE;
                                ready_o  <= 1'b1;
                                result_o <= 64'd0;
                            end else begin
                                state    <= S_IDLE;
                            end
                        end
                    end
                end
                S_CALC: begin                                 // edges E1 .. E34
                    if (annul_i) begin
                        if (cnt == 6'd33 && start_i) begin    // annul on result edge: undefined
                            state    <= 2'bxx;
                            ready_o  <= 1'bx;
                            result_o <= 64'hx;
                        end else begin
                            state    <= S_IDLE;
                        end
                    end else begin
                        cnt <= cnt + 6'd1;
                        if (cnt == 6'd32) begin               // E33: sign correction
                            q = mag1 / mag2;
                            r = mag1 % mag2;
                            if (signed_div_i && (opdata1_i[31] ^ opdata2_i[31])) q = ~q + 32'd1;
                            if (signed_div_i && opdata1_i[31])                   r = ~r + 32'd1;
                            res <= mag1[31] ? 64'hx : {r, q};
                        end
                        if (cnt == 6'd33) begin               // E34: result edge
                            if (start_i) begin
                                state    <= S_DONE;
                                ready_o  <= 1'b1;
                                result_o <= res;
                            end else begin
                                state    <= S_IDLE;
                            end
                        end
                    end
                end
                S_DONE: begin
                    if (!start_i) begin
                        state    <= S_IDLE;
                        ready_o  <= 1'b0;
                        result_o <= 64'd0;
                    end else if (annul_i) begin
                        state    <= 2'bxx;                    // undefined, never stimulated
                        ready_o  <= 1'bx;
                        result_o <= 64'hx;
                    end
                end
                default: begin
                    state    <= 2'bxx;
                    ready_o  <= 1'bx;
                    result_o <= 64'hx;
                end
            endcase
        end
    end
endmodule
