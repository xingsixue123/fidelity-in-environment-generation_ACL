// Reference: iterative subtractive-Euclid GCD/LCM FSM (IDLE -> RUN -> FIN -> IDLE).
//  edge e0 : vld_in sampled in IDLE, A/B latched
//  e1..ek  : one subtraction per edge while a != b
//  e(k+1)  : a == b detected -> state FIN
//  e(k+2)  : Finish cycle: mcd/lcm latched, vld_out pulsed high for exactly one cycle
// Operands are never zero in the testbench (behaviour for 0 is not specified).
module RefModule #(
    parameter DATA_W = 8
)(
    input  wire                clk,
    input  wire                rst_n,
    input  wire [DATA_W-1:0]   A,
    input  wire [DATA_W-1:0]   B,
    input  wire                vld_in,
    output reg  [2*DATA_W-1:0] lcm_out,
    output reg  [DATA_W-1:0]   mcd_out,
    output reg                 vld_out
);
    localparam [1:0] IDLE = 2'd0, RUN = 2'd1, FIN = 2'd2;
    reg [1:0]          state;
    reg [DATA_W-1:0]   a_r, b_r;
    reg [2*DATA_W-1:0] prod_r;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state   <= IDLE;
            a_r     <= {DATA_W{1'b0}};
            b_r     <= {DATA_W{1'b0}};
            prod_r  <= {(2*DATA_W){1'b0}};
            lcm_out <= {(2*DATA_W){1'b0}};
            mcd_out <= {DATA_W{1'b0}};
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                IDLE: if (vld_in) begin
                    a_r    <= A;
                    b_r    <= B;
                    prod_r <= {{DATA_W{1'b0}}, A} * {{DATA_W{1'b0}}, B};
                    state  <= RUN;
                end
                RUN: begin
                    if (a_r == b_r)      state <= FIN;
                    else if (a_r > b_r)  a_r <= a_r - b_r;
                    else                 b_r <= b_r - a_r;
                end
                FIN: begin
                    mcd_out <= a_r;
                    lcm_out <= prod_r / {{DATA_W{1'b0}}, a_r};
                    vld_out <= 1'b1;
                    state   <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
