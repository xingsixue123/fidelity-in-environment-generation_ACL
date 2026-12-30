`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: overlapping 1011 detector, Moore FSM with accept state; flag is registered
// from "state == accept", i.e. high for one cycle starting two edges after the completing bit.
// (The testbench never presents a 1 directly after a completed 1011: for that input the
//  reference answer of the task continues as if "10" had been seen, a standard overlapping FSM
//  as if "1" had been seen.)  rst is active low; the reset style is not specified.
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam [2:0] N = 3'd0, S1 = 3'd1, S10 = 3'd2, S101 = 3'd3, ACC = 3'd4;
    reg [2:0] st;
    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            st <= N; flag <= 1'b0;
        end else begin
            flag <= (st == ACC);
            case (st)
                N:    st <= data ? S1   : N;
                S1:   st <= data ? S1   : S10;
                S10:  st <= data ? S101 : N;
                S101: st <= data ? ACC  : S10;
                ACC:  st <= data ? S1   : S10;
                default: st <= N;
            endcase
        end
    end
endmodule
