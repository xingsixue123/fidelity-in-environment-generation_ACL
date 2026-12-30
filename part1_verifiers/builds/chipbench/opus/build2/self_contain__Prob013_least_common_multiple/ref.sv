`timescale 1 ps/1 ps
// Reference: GCD (mcd_out) and LCM (lcm_out) of two unsigned DATA_W-bit numbers by iterative
// subtraction. IDLE: vld_in=1 latches A, B and A*B. CALC: one subtraction per clock until a==b.
// FINISH: one dedicated cycle in which the results are latched and vld_out is pulsed for exactly
// one cycle. Asynchronous active-low reset (the testbench accepts any reset kind).
module RefModule #(parameter DATA_W = 8) (
    input  wire                  clk,
    input  wire                  rst_n,
    input  wire [DATA_W-1:0]     A,
    input  wire [DATA_W-1:0]     B,
    input  wire                  vld_in,
    output reg  [2*DATA_W-1:0]   lcm_out,
    output reg  [DATA_W-1:0]     mcd_out,
    output reg                   vld_out
);
    localparam logic [1:0] S_IDLE = 2'd0, S_CALC = 2'd1, S_FIN = 2'd2;
    reg [1:0]          state;
    reg [DATA_W-1:0]   a, b;
    reg [2*DATA_W-1:0] prod;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= S_IDLE; a <= '0; b <= '0; prod <= '0;
            lcm_out <= '0; mcd_out <= '0; vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                S_IDLE: if (vld_in) begin
                    a <= A; b <= B; prod <= A * B; state <= S_CALC;
                end
                S_CALC: begin
                    if (a == b)     state <= S_FIN;
                    else if (a > b) a <= a - b;
                    else            b <= b - a;
                end
                default: begin   // S_FIN
                    mcd_out <= a;
                    lcm_out <= prod / a;
                    vld_out <= 1'b1;
                    state   <= S_IDLE;
                end
            endcase
        end
    end
endmodule
