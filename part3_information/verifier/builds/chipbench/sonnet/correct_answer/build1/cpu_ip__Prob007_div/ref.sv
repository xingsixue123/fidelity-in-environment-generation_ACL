// Reference model for the divider (written from the task prompt).
//  - E0 is the rising edge that samples start_i=1 while idle.  E(n) is the n-th rising edge after E0.
//  - Operands (magnitudes) are taken at E0.  Zero divisor is detected at E0.
//  - Non-zero divisor: the result is computed at E33 (signs follow signed_div_i/opdata1_i[31]/opdata2_i[31]
//    as seen at E33, i.e. "the clock edge before ready_o rises") and ready_o rises at E34 if start_i=1 at E34,
//    otherwise the result is discarded and the unit returns to idle.
//  - Zero divisor: ready_o rises at E2 with result 0 if start_i=1 at E2, otherwise back to idle.
//  - Ready: ready_o/result_o hold while start_i=1; the first edge sampling start_i=0 returns to idle.
//  - annul_i at an edge E1..E33 of a non-zero-divisor division aborts it (back to idle, ready_o stays 0).
//  - Reset (synchronous): idle.   result_o is 0 whenever ready_o is 0.
module RefModule (
    input         clk,
    input         rst,
    input         signed_div_i,
    input  [31:0] opdata1_i,
    input  [31:0] opdata2_i,
    input         start_i,
    input         annul_i,
    output [63:0] result_o,
    output        ready_o
);
    localparam [1:0] M_IDLE = 2'd0, M_BUSY = 2'd1, M_READY = 2'd2;

    reg [1:0]  mode;
    reg [5:0]  age;       // number of edges since E0 (0 right after E0)
    reg        dz;        // divisor was zero at E0
    reg [31:0] mag_a;     // |dividend| captured at E0
    reg [31:0] mag_b;     // |divisor|  captured at E0
    reg [63:0] res;

    wire [5:0] n = age + 6'd1;      // index of the coming edge relative to E0

    wire [31:0] q_mag = (mag_b == 32'd0) ? 32'd0 : (mag_a / mag_b);
    wire [31:0] r_mag = (mag_b == 32'd0) ? 32'd0 : (mag_a % mag_b);
    wire        neg_q = signed_div_i & (opdata1_i[31] ^ opdata2_i[31]);
    wire        neg_r = signed_div_i & opdata1_i[31];
    wire [31:0] q_fin = neg_q ? (32'd0 - q_mag) : q_mag;
    wire [31:0] r_fin = neg_r ? (32'd0 - r_mag) : r_mag;

    assign ready_o  = (mode == M_READY);
    assign result_o = (mode == M_READY) ? res : 64'd0;

    always @(posedge clk) begin
        if (rst) begin
            mode  <= M_IDLE;
            age   <= 6'd0;
            dz    <= 1'b0;
            mag_a <= 32'd0;
            mag_b <= 32'd0;
            res   <= 64'd0;
        end else begin
            case (mode)
                M_IDLE: begin
                    if (start_i) begin
                        mag_a <= (signed_div_i & opdata1_i[31]) ? (32'd0 - opdata1_i) : opdata1_i;
                        mag_b <= (signed_div_i & opdata2_i[31]) ? (32'd0 - opdata2_i) : opdata2_i;
                        dz    <= (opdata2_i == 32'd0);
                        age   <= 6'd0;
                        mode  <= M_BUSY;
                    end
                end
                M_BUSY: begin
                    if (annul_i) begin
                        mode <= M_IDLE;
                    end else begin
                        age <= age + 6'd1;
                        if (dz) begin
                            if (n == 6'd2) begin
                                res  <= 64'd0;
                                mode <= start_i ? M_READY : M_IDLE;
                            end
                        end else begin
                            if (n == 6'd33) res <= {r_fin, q_fin};
                            if (n == 6'd34) mode <= start_i ? M_READY : M_IDLE;
                        end
                    end
                end
                M_READY: begin
                    if (!start_i) mode <= M_IDLE;
                end
                default: mode <= M_IDLE;
            endcase
        end
    end
endmodule
