module RefModule(input clk,rst_n,input[1:0]wave_choice,output reg[4:0]wave);
reg[3:0]cnt;reg dir_up;reg[1:0]last;wire chg=wave_choice!=last;wire[3:0]cnt_now=chg?0:cnt;wire dir_now=chg?(wave==0):dir_up;
always @(posedge clk or negedge rst_n)if(!rst_n)begin wave<=0;cnt<=0;dir_up<=1;last<=0;end else begin
 last<=wave_choice;cnt<=(cnt_now==9)?0:cnt_now+1'b1;
 case(wave_choice)
  0:if(cnt_now==9)wave<=(wave==20)?0:20;
  1:wave<=(wave==20)?0:wave+1'b1;
  2:if(dir_now)begin if(wave==20)begin wave<=19;dir_up<=0;end else begin wave<=wave+1'b1;dir_up<=1;end end
    else begin if(wave==0)begin wave<=1;dir_up<=1;end else begin wave<=wave-1'b1;dir_up<=0;end end
  default:wave<=wave;
 endcase
end endmodule
