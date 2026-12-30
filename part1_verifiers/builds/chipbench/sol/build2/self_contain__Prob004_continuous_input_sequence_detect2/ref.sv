module RefModule(input clk, input rst_n, input data, input data_valid, output logic match);
reg [2:0] st; always @(posedge clk or negedge rst_n) if(!rst_n) st<=0; else if(!data_valid) st<=0; else case(st) 0:st<=data?0:1;1:st<=data?2:1;2:st<=data?3:1;3:st<=data?0:4;4:st<=data?0:1;default:st<=0;endcase assign match=rst_n&&(st==4);
endmodule
