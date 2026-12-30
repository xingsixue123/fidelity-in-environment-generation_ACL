module RefModule(input clk,rst_n,pass_request,output reg [7:0] clock,output reg red,yellow,green);
reg [1:0] state,enable_state;
reg [7:0] cnt;
reg [1:0] startup;
reg [7:0] next_cnt;
reg [1:0] next_state;
always @* begin
 next_cnt=cnt;next_state=state;
 if(state==1 && pass_request && cnt>10) next_cnt=10;
 else if(cnt==3) begin
   case(state)
    0:begin next_state=1;next_cnt=60;end
    1:begin next_state=2;next_cnt=5;end
    2:begin next_state=0;next_cnt=10;end
    default:begin next_state=0;next_cnt=10;end
   endcase
 end else if(cnt>0) next_cnt=cnt-1'b1;
end
always @(posedge clk or negedge rst_n) if(!rst_n) begin
 state<=3;enable_state<=3;startup<=0;cnt<=10;clock<=10;
 red<=0;yellow<=0;green<=0;
end else if(startup<3) begin
 startup<=startup+1'b1;
 if(startup==0) clock<=9;
 else if(startup==1) clock<=8;
 else begin
  state<=0;enable_state<=0;cnt<=10;clock<=10;
  red<=1;yellow<=0;green<=0;
 end
end else begin
 cnt<=next_cnt;clock<=next_cnt;state<=next_state;
 enable_state<=state;
 red<=enable_state==0;
 green<=enable_state==1;
 yellow<=enable_state==2;
end
endmodule
