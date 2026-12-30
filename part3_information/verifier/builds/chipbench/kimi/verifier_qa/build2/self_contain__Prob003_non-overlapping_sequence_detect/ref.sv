module RefModule(input clk,rst_n,data,output match,not_match);localparam RUN=0,GOOD=1,BAD=2;reg[1:0]state;reg[2:0]count;reg[4:0]prefix;
always @(posedge clk or negedge rst_n)if(!rst_n)begin state<=RUN;count<=0;prefix<=0;end else if(state!=RUN)begin state<=RUN;count<=0;prefix<=0;end
else if(count==5)begin state<=({prefix,data}==6'b011100)?GOOD:BAD;count<=0;prefix<=0;end else begin prefix<={prefix[3:0],data};count<=count+1;end
assign match=rst_n&&(state==GOOD);assign not_match=rst_n&&(state==BAD);endmodule
