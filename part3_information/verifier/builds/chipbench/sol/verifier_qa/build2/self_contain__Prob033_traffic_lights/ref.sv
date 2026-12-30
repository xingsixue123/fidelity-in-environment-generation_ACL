module RefModule(clk,rst_n,pass_request,clock,red,yellow,green);
input clk;input rst_n;input pass_request;
output [7:0] clock;output red;output yellow;output green;
reg [7:0] clock; reg red,yellow,green;
reg [7:0] cnt;
reg [1:0] phase,enable,boot;
always @(posedge clk or negedge rst_n) if(!rst_n) begin
cnt<=10; clock<=10; phase<=0; enable<=0; boot<=0;
red<=0; yellow<=0; green<=0;
end else begin
red<=enable==1; green<=enable==2; yellow<=enable==3; enable<=phase;
if(boot<3) begin
boot<=boot+1'b1; phase<=1;
if(boot==0) begin cnt<=9; clock<=9; end
else if(boot==1) begin cnt<=8; clock<=8; end
else begin cnt<=10; clock<=10; end
end else begin
if(cnt==3) phase<=phase==1?2:phase==2?3:1;
if(cnt==1) begin
if(phase==2) begin cnt<=60; clock<=60; end
else if(phase==3) begin cnt<=5; clock<=5; end
else begin cnt<=10; clock<=10; end
end else if(phase==2 && pass_request && cnt>10) begin cnt<=10; clock<=10; end
else begin cnt<=cnt-1'b1; clock<=cnt-1'b1; end
end
end
endmodule
