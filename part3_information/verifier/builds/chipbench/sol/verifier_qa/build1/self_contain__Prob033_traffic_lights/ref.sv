module RefModule(input wire clk,
input wire rst_n,
input wire pass_request,
output logic [7:0] clock,
output logic red,
output logic yellow,
output logic green);
reg [1:0] state,next_state;reg [1:0] warm;reg [7:0] cnt;reg er,ey,eg;always @(posedge clk or negedge rst_n) if(!rst_n) begin warm<=0;state<=0;next_state<=0;cnt<=10;clock<=10;er<=0;ey<=0;eg<=0;red<=0;yellow<=0;green<=0;end else begin red<=er;yellow<=ey;green<=eg;if(warm<2) begin warm<=warm+1'b1;cnt<=cnt-1'b1;clock<=cnt-1'b1;end else if(warm==2) begin warm<=3;cnt<=10;clock<=10;state<=1;er<=1;red<=1;end else begin if(state==2 && pass_request && cnt>10) begin cnt<=10;clock<=10;end else if(cnt==3) begin case(state) 1:begin state<=2;cnt<=60;clock<=60;end 2:begin state<=3;cnt<=5;clock<=5;end 3:begin state<=1;cnt<=10;clock<=10;end endcase end else begin cnt<=cnt-1'b1;clock<=cnt-1'b1;end er<=state==1;eg<=state==2;ey<=state==3;end end
endmodule
