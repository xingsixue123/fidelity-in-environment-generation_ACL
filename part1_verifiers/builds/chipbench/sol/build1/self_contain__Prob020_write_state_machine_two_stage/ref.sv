module RefModule (input clk, input rst, input data, output wire flag);

reg [2:0] state;
assign flag=rst&&(state==4);
always @(posedge clk or negedge rst) begin
 if(!rst) state<=0;
 else if(state==4) state<=data?1:0;
 else if(data) state<=state+1;
end
endmodule
