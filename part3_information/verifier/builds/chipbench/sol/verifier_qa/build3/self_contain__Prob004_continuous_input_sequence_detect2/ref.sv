module RefModule (input wire clk, input wire rst_n, input wire data, input wire data_valid, output logic match);
integer s; always @(posedge clk or negedge rst_n) if(!rst_n) s<=0; else if(s==4) s<=data_valid && !data ? 1 : 0; else if(data_valid) case(s) 0:s<=data?0:1; 1:s<=data?2:1; 2:s<=data?3:1; 3:s<=data?0:4; default:s<=0; endcase; always @* match=rst_n && s==4;
endmodule
