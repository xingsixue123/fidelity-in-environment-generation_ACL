`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input  clk,
    input  rst_n,
    output reg data
);
    // 6-bit register initialised to 001011 that rotates left every clock; data is the registered copy of bit 5
    // (so it lags the rotation by one cycle).  rst_n is an active-low ASYNCHRONOUS reset: data = 0 while rst_n is low
    // and the sequence restarts: after the reset is released the data after the 1st, 2nd, ... clock edge is 0,0,1,0,1,1,0,0,1,0,1,1,...
    reg [5:0] r;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            r    <= 6'b001011;
            data <= 1'b0;
        end else begin
            data <= r[5];
            r    <= {r[4:0], r[5]};
        end
    end
endmodule
