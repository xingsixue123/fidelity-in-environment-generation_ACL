module TopModule(input [3:0] data, input [1:0] sel, output reg out); always @* out=data[sel]; endmodule
