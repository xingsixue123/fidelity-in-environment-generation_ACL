// Reference: GCD/LCM by repeated subtraction (async active-low reset).
//  E0 (idle, vld_in=1): load A, B (requests while busy are ignored);
//  each following edge performs one subtraction while A != B;
//  the next edge detects equality (Finish state);
//  the edge after that raises vld_out for exactly one cycle with mcd_out = GCD, lcm_out = A*B/GCD.
//  A pair needing k subtractions gives vld_out at the (k+2)th edge after E0.
module RefModule #(
    parameter DATA_W = 8
) (
    input                     clk,
    input                     rst_n,
    input      [DATA_W-1:0]   A,
    input      [DATA_W-1:0]   B,
    input                     vld_in,
    output reg [DATA_W*2-1:0] lcm_out,
    output reg [DATA_W-1:0]   mcd_out,
    output reg                vld_out
);
    localparam S_IDLE = 2'd0, S_RUN = 2'd1, S_FIN = 2'd2;
    reg [1:0]          state;
    reg [DATA_W-1:0]   a, b;
    reg [DATA_W*2-1:0] prod;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state   <= S_IDLE;
            a       <= 0;
            b       <= 0;
            prod    <= 0;
            lcm_out <= 0;
            mcd_out <= 0;
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                S_IDLE: if (vld_in) begin
                    a     <= A;
                    b     <= B;
                    prod  <= A * B;
                    state <= S_RUN;
                end
                S_RUN: begin
                    if (a > b)      a <= a - b;
                    else if (b > a) b <= b - a;
                    else            state <= S_FIN;
                end
                default: begin   // S_FIN
                    vld_out <= 1'b1;
                    mcd_out <= a;
                    lcm_out <= prod / a;
                    state   <= S_IDLE;
                end
            endcase
        end
    end
endmodule
