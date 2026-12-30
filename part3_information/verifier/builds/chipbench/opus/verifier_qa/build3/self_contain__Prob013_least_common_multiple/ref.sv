// Reference: GCD by repeated subtraction, LCM = A*B/GCD.
//   edge L      : IDLE samples vld_in=1, loads A, B (and A*B)
//   edges L+1.. : one subtraction per edge while the operands differ
//   next edge   : equality detected -> FINISH
//   next edge   : vld_out=1 for one cycle with lcm_out / mcd_out
// Requests while busy are ignored. Async active-low reset.
module RefModule #(
    parameter DATA_W = 8
) (
    input                       clk,
    input                       rst_n,
    input      [DATA_W-1:0]     A,
    input      [DATA_W-1:0]     B,
    input                       vld_in,
    output reg [DATA_W*2-1:0]   lcm_out,
    output reg [DATA_W-1:0]     mcd_out,
    output reg                  vld_out
);
    localparam [1:0] IDLE = 2'd0, CALC = 2'd1, FIN = 2'd2;
    reg [1:0]          state;
    reg [DATA_W-1:0]   ra, rb;
    reg [DATA_W*2-1:0] prod;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state   <= IDLE;
            ra      <= '0;
            rb      <= '0;
            prod    <= '0;
            vld_out <= 1'b0;
            lcm_out <= '0;
            mcd_out <= '0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                IDLE: if (vld_in) begin
                    ra    <= A;
                    rb    <= B;
                    prod  <= A * B;
                    state <= CALC;
                end
                CALC: begin
                    if (ra != rb) begin
                        if (ra > rb) ra <= ra - rb;
                        else         rb <= rb - ra;
                    end else begin
                        state <= FIN;
                    end
                end
                FIN: begin
                    vld_out <= 1'b1;
                    mcd_out <= ra;
                    lcm_out <= prod / ra;
                    state   <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
