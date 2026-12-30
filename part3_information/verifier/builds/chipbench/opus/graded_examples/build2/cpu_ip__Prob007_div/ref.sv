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
    // Behavioural model of the 32-cycle shift/subtract divider:
    //  edge E0  : start_i=1 (and annul_i=0) sampled while idle -> operand magnitudes captured
    //  edges E1..E33 : calculation (annul_i=1 on any of them cancels -> idle)
    //  edge E33 : sign correction with signed_div_i/opdata1_i/opdata2_i of that edge
    //  edge E34 : ready_o=1 with result_o={remainder,quotient} if start_i=1, else discard -> idle
    //  divisor 0: ready_o=1, result_o=0 on edge E2 (if start_i=1 there)
    //  ready_o/result_o hold while start_i=1 and clear on the first edge with start_i=0.
    localparam IDLE = 2'd0, BUSY = 2'd1, DONE = 2'd2;
    reg [1:0]  state;
    reg [5:0]  cnt;          // number of edges since E0
    reg [31:0] mag1, mag2;
    reg        zero_div;
    reg [63:0] res;

    wire [31:0] q_mag = (mag2 == 32'd0) ? 32'd0 : mag1 / mag2;
    wire [31:0] r_mag = (mag2 == 32'd0) ? 32'd0 : mag1 % mag2;

    always @(posedge clk) begin
        if (rst) begin
            state <= IDLE; cnt <= 6'd0; ready_o <= 1'b0; result_o <= 64'd0;
            mag1 <= 32'd0; mag2 <= 32'd0; zero_div <= 1'b0; res <= 64'd0;
        end else begin
            case (state)
                IDLE: begin
                    ready_o <= 1'b0; result_o <= 64'd0;
                    if (start_i && !annul_i) begin
                        state    <= BUSY;
                        cnt      <= 6'd0;
                        mag1     <= (signed_div_i && opdata1_i[31]) ? -opdata1_i : opdata1_i;
                        mag2     <= (signed_div_i && opdata2_i[31]) ? -opdata2_i : opdata2_i;
                        zero_div <= (opdata2_i == 32'd0);
                    end
                end
                BUSY: begin
                    if (annul_i && !zero_div && cnt <= 6'd32) begin
                        state <= IDLE;                       // cancelled mid-calculation
                    end else begin
                        cnt <= cnt + 6'd1;
                        if (cnt + 6'd1 == 6'd33) begin       // sign correction edge
                            res[31:0]  <= (signed_div_i && (opdata1_i[31] ^ opdata2_i[31])) ? -q_mag : q_mag;
                            res[63:32] <= (signed_div_i && opdata1_i[31]) ? -r_mag : r_mag;
                        end
                        if (cnt + 6'd1 == (zero_div ? 6'd2 : 6'd34)) begin
                            if (start_i) begin
                                state    <= DONE;
                                ready_o  <= 1'b1;
                                result_o <= zero_div ? 64'd0 : res;
                            end else begin
                                state <= IDLE;               // start dropped: result discarded
                            end
                        end
                    end
                end
                default: begin                              // DONE
                    if (!start_i) begin
                        state <= IDLE; ready_o <= 1'b0; result_o <= 64'd0;
                    end
                end
            endcase
        end
    end
endmodule
