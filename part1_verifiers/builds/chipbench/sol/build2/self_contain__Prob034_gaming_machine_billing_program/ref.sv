module RefModule(input clk, input rst_n, input [9:0] money, input set, input boost, output logic [9:0] remain, output logic yellow, output logic red);
always @(posedge clk or negedge rst_n) if(!rst_n) begin remain<=0;yellow<=0;red<=0;end else begin if(set) remain<=remain+money;else if(remain>=(boost?2:1)) remain<=remain-(boost?2:1);yellow<=remain>0&&remain<10;red<=remain<(boost?2:1);end
endmodule
