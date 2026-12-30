`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 5-state Moore machine (table of the task), flag = (state == S4),
// rst asynchronous active low, flag = 0 while rst is low.
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    reg [2:0] cur;
    always @(posedge clk or negedge rst) begin
        if (!rst) cur <= 3'd0;
        else case (cur)
            3'd0: cur <= data ? 3'd1 : 3'd0;
            3'd1: cur <= data ? 3'd2 : 3'd1;
            3'd2: cur <= data ? 3'd3 : 3'd2;
            3'd3: cur <= data ? 3'd4 : 3'd3;
            3'd4: cur <= data ? 3'd1 : 3'd0;
            default: cur <= 3'd0;
        endcase
    end
    always @(*) flag = rst && (cur == 3'd4);
endmodule
