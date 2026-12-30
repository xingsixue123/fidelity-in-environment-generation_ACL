module RefModule(input clk,rst_n,data,data_valid,output match);reg[2:0]st;
always @(posedge clk or negedge rst_n)if(!rst_n)st<=0;else if(st==4)begin if(data_valid&&!data)st<=1;else st<=0;end
else if(data_valid)case(st)0:st<=data?0:1;1:st<=data?2:1;2:st<=data?3:1;3:st<=data?0:4;default:st<=0;endcase
assign match=rst_n&&(st==4);endmodule
