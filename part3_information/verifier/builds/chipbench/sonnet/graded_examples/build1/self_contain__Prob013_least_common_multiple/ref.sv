`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input         clk,
    input         rst_n,
    input  [7:0]  A,
    input  [7:0]  B,
    input         vld_in,
    output reg [15:0] lcm_out,
    output reg [7:0]  mcd_out,
    output reg        vld_out
);
    // DATA_W = 8.  FSM: IDLE -> RUN (subtractive Euclid, one subtraction per clock, stops when A==B)
    //                  -> FIN (one dedicated cycle: latch GCD/LCM, pulse vld_out for exactly one cycle) -> IDLE
    localparam [1:0] IDLE = 2'd0, RUN = 2'd1, FIN = 2'd2;

    reg [1:0]  state;
    reg [7:0]  a_r, b_r;
    reg [15:0] prod_r;                 // A*B, divided by the GCD in the Finish cycle

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state   <= IDLE;
            a_r     <= 8'd0;
            b_r     <= 8'd0;
            prod_r  <= 16'd0;
            lcm_out <= 16'd0;
            mcd_out <= 8'd0;
            vld_out <= 1'b0;
        end else begin
            vld_out <= 1'b0;
            case (state)
                IDLE: if (vld_in) begin
                    a_r    <= A;
                    b_r    <= B;
                    prod_r <= A * B;
                    state  <= RUN;
                end
                RUN: begin
                    if (a_r == b_r || a_r == 8'd0 || b_r == 8'd0)   // zero operands are outside the spec; just do not hang
                        state <= FIN;
                    else if (a_r > b_r)
                        a_r <= a_r - b_r;
                    else
                        b_r <= b_r - a_r;
                end
                FIN: begin
                    mcd_out <= a_r | b_r;                                   // converged value (== GCD)
                    lcm_out <= (a_r | b_r) == 8'd0 ? 16'd0 : prod_r / (a_r | b_r);
                    vld_out <= 1'b1;
                    state   <= IDLE;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
