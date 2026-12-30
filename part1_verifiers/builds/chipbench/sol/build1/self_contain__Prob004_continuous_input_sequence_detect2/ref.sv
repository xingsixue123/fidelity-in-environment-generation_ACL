module RefModule (input clk, input rst_n, input data, input data_valid, output wire match);

reg [2:0] state;
assign match=rst_n&&(state==4);
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) state<=0;
 else if(!data_valid) begin if(state==4) state<=0;end
 else case(state)
 0:state<=data?0:1;
 1:state<=data?2:1;
 2:state<=data?3:1;
 3:state<=data?0:4;
 4:state<=data?0:1;
 endcase
end
endmodule
