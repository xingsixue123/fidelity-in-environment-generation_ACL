// Reference 7:1 divider with 50% duty cycle (Clarification): mod-7 counter on posedge clk_in; clkp (posedge-clocked) set when
// cnt==3, cleared when cnt==6; clkn identical but negedge-clocked; clk_out7 = clkp | clkn. Reset (rst, active low) clears all
// registers (asynchronously here; the testbench does not distinguish sync/async reset).
module RefModule (
    input  wire rst,
    input  wire clk_in,
    output wire clk_out7
);
    localparam N = 7;
    reg [3:0] cnt;
    reg       clkp, clkn;

    always @(posedge clk_in or negedge rst) begin
        if (!rst)               cnt <= 4'd0;
        else if (cnt == N-1)    cnt <= 4'd0;
        else                    cnt <= cnt + 4'd1;
    end

    always @(posedge clk_in or negedge rst) begin
        if (!rst)                    clkp <= 1'b0;
        else if (cnt == (N >> 1))    clkp <= 1'b1;
        else if (cnt == N-1)         clkp <= 1'b0;
    end

    always @(negedge clk_in or negedge rst) begin
        if (!rst)                    clkn <= 1'b0;
        else if (cnt == (N >> 1))    clkn <= 1'b1;
        else if (cnt == N-1)         clkn <= 1'b0;
    end

    assign clk_out7 = clkp | clkn;
endmodule
