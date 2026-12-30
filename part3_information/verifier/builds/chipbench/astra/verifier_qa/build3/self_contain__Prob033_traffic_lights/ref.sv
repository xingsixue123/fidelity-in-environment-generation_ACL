module RefModule (
    input wire clk,
    input wire rst_n,
    input wire pass_request,
    output logic [7:0] clock,
    output logic red,
    output logic yellow,
    output logic green
);
integer state;
reg [2:0] enables;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin state<=0;enables<=0;{red,green,yellow}<=0;clock<=10;end
 else begin
  case(state)
   0:state<=1;
   1:if(clock==3) state<=2;
   2:if(clock==3) state<=3;
   3:if(clock==3) state<=1;
  endcase
  case(state) 0:enables<=0;1:enables<=3'b100;2:enables<=3'b010;3:enables<=3'b001;endcase
  {red,green,yellow}<=enables;
  if(enables!={red,green,yellow}) begin
   case(enables) 3'b100:clock<=10;3'b010:clock<=60;3'b001:clock<=5;default:clock<=clock-1'b1;endcase
  end else if(green && pass_request && clock>10) clock<=10;
  else clock<=clock-1'b1;
 end
endmodule
