module RefModule(input clk, input rst, input data, output logic flag);
reg [2:0] st;always @(posedge clk or negedge rst) if(!rst) st<=0;else case(st) 0:st<=data?1:0;1:st<=data?2:1;2:st<=data?3:2;3:st<=data?4:3;4:st<=data?1:0;default:st<=0;endcase always @* flag=rst&&(st==4);
endmodule
