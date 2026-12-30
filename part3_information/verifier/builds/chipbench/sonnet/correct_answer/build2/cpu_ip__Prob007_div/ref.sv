// Reference model of the shift/subtract divider (cycle-accurate behavioural version).
//  E0  = clock edge that samples start_i = 1 while idle (operand magnitudes / zero flag are latched here)
//  E34 = edge where ready_o rises (E2 for a zero divisor); start_i must be 1 at that edge, otherwise the
//        result is discarded and the unit returns to idle.
//  The result (with the sign correction taken from signed_div_i/opdata1_i/opdata2_i at E33, the edge
//  before ready_o rises) is registered at E33 (E1 for a zero divisor).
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
    reg        busy;
    reg        ready;
    reg [6:0]  cnt;       // number of edges since E0, minus one
    reg        zero_op;
    reg [31:0] mag_a;
    reg [31:0] mag_b;
    reg [63:0] res;

    wire [31:0] q_mag = (mag_b == 32'd0) ? 32'd0 : (mag_a / mag_b);
    wire [31:0] r_mag = (mag_b == 32'd0) ? 32'd0 : (mag_a % mag_b);
    wire        neg_q = signed_div_i & (opdata1_i[31] ^ opdata2_i[31]);
    wire        neg_r = signed_div_i & opdata1_i[31];
    wire [31:0] q_fin = neg_q ? (32'd0 - q_mag) : q_mag;
    wire [31:0] r_fin = neg_r ? (32'd0 - r_mag) : r_mag;

    wire [6:0] last_calc = zero_op ? 7'd0  : 7'd32;   // edge E33 / E1 : result registered
    wire [6:0] last_edge = zero_op ? 7'd1  : 7'd33;   // edge E34 / E2 : ready_o rises

    assign ready_o  = ready;
    assign result_o = ready ? res : 64'd0;

    always @(posedge clk) begin
        if (rst) begin
            busy    <= 1'b0;
            ready   <= 1'b0;
            cnt     <= 7'd0;
            zero_op <= 1'b0;
            mag_a   <= 32'd0;
            mag_b   <= 32'd0;
            res     <= 64'd0;
        end else if (ready) begin
            if (!start_i) ready <= 1'b0;
        end else if (busy) begin
            if (annul_i) begin
                busy <= 1'b0;
            end else begin
                if (cnt == last_calc)
                    res <= zero_op ? 64'd0 : {r_fin, q_fin};
                if (cnt == last_edge) begin
                    busy <= 1'b0;
                    if (start_i) ready <= 1'b1;
                end
                cnt <= cnt + 7'd1;
            end
        end else if (start_i) begin
            busy    <= 1'b1;
            cnt     <= 7'd0;
            zero_op <= (opdata2_i == 32'd0);
            mag_a   <= (signed_div_i & opdata1_i[31]) ? (32'd0 - opdata1_i) : opdata1_i;
            mag_b   <= (signed_div_i & opdata2_i[31]) ? (32'd0 - opdata2_i) : opdata2_i;
        end
    end
endmodule
