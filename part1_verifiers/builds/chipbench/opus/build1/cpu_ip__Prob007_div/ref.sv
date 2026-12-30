// Reference: OpenMIPS-style multi-cycle divider (synchronous, posedge clk).
// E0 = edge sampling start_i=1 (idle, annul_i=0). opdata2_i==0 -> ready_o/result_o(=0) after E2.
// Otherwise 32 shift/subtract steps (E1..E32), sign correction at E33 using signed_div_i/opdata*_i
// of that edge, result/ready at E34 if start_i=1 then (else discard -> idle). Result and ready hold
// while start_i stays 1 and clear on the first edge sampling start_i=0. annul_i cancels the
// calculation (E1..E33). result_o = 0 whenever ready_o = 0.
// Sign correction exactly as worded in the prompt: quotient negated if signed and the operand signs
// differ, remainder negated if signed and opdata1_i is negative.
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
    localparam FREE = 2'd0, BYZERO = 2'd1, ON = 2'd2, DONE = 2'd3;
    reg [1:0]  state;
    reg [5:0]  cnt;
    reg [64:0] dividend;
    reg [31:0] divisor;
    reg [31:0] t1, t2;
    wire [32:0] div_temp = {1'b0, dividend[63:32]} - {1'b0, divisor};

    always @(posedge clk) begin
        if (rst) begin
            state <= FREE; ready_o <= 1'b0; result_o <= 64'd0;
        end else begin
            case (state)
                FREE: begin
                    if (start_i && !annul_i) begin
                        if (opdata2_i == 32'd0) state <= BYZERO;
                        else begin
                            state <= ON;
                            cnt <= 6'd0;
                            t1 = (signed_div_i && opdata1_i[31]) ? (~opdata1_i + 32'd1) : opdata1_i;
                            t2 = (signed_div_i && opdata2_i[31]) ? (~opdata2_i + 32'd1) : opdata2_i;
                            dividend <= {32'd0, t1, 1'b0};
                            divisor  <= t2;
                        end
                    end else begin
                        ready_o <= 1'b0; result_o <= 64'd0;
                    end
                end
                BYZERO: begin
                    dividend <= 65'd0;
                    state <= DONE;
                end
                ON: begin
                    if (!annul_i) begin
                        if (cnt != 6'd32) begin
                            if (div_temp[32]) dividend <= {dividend[63:0], 1'b0};
                            else              dividend <= {div_temp[31:0], dividend[31:0], 1'b1};
                            cnt <= cnt + 6'd1;
                        end else begin
                            if (signed_div_i && (opdata1_i[31] ^ opdata2_i[31]))
                                dividend[31:0] <= ~dividend[31:0] + 32'd1;
                            if (signed_div_i && opdata1_i[31])
                                dividend[64:33] <= ~dividend[64:33] + 32'd1;
                            state <= DONE;
                            cnt <= 6'd0;
                        end
                    end else begin
                        state <= FREE;
                    end
                end
                DONE: begin
                    result_o <= {dividend[64:33], dividend[31:0]};
                    ready_o <= 1'b1;
                    if (!start_i) begin
                        state <= FREE; ready_o <= 1'b0; result_o <= 64'd0;
                    end
                end
            endcase
        end
    end
endmodule
