module RefModule(clk,rst_n,data,data_valid,match);
input clk;input rst_n;input data;input data_valid;
output match;
reg [2:0] state; reg match; always @(posedge clk or negedge rst_n) if (!rst_n) state<=0; else case(state) 0: if(data_valid && !data) state<=1; 1: if(data_valid) state<= data?2:1; 2: if(data_valid) state<= data?3:1; 3: if(data_valid) state<= data?0:4; 4: if(!data_valid || data) state<=0; else state<=1; default: state<=0; endcase always @* match=rst_n && state==4;
endmodule
