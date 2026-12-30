module RefModule(input clk,input rst,input signed_div_i,input [31:0] opdata1_i,input [31:0] opdata2_i,input start_i,input annul_i,output logic [63:0] result_o,output logic ready_o);
  localparam IDLE=0,WAIT=1,DIVIDE=2,DONE=3;
  logic [1:0] state; logic [5:0] count;
  logic [31:0] divisor; logic [63:0] working;
  logic zero;
  logic [31:0] q,r;
  always @(posedge clk or posedge rst) begin
    if(rst) begin
      state<=IDLE; ready_o<=0; result_o<=0; count<=0;
    end else begin
      case(state)
        IDLE: if(start_i) begin
          zero<=(opdata2_i==0);
          if(opdata2_i==0) begin state<=WAIT; count<=0; end
          else begin
            divisor <= (signed_div_i && opdata2_i[31]) ? (~opdata2_i+1) : opdata2_i;
            working <= {{32{(signed_div_i && opdata1_i[31])}}, (signed_div_i && opdata1_i[31] ? 32'(~opdata1_i+1) : opdata1_i)};
            state<=DIVIDE; count<=0;
          end
        end
        DIVIDE: if(annul_i) begin state<=IDLE; ready_o<=0; result_o<=0; end
        else begin
          working <= {working[62:0],1'b0};
          if(working[63:32] >= divisor) working[63:32] <= working[63:32] - divisor;
          working[0] <= ~working[63];
          if(count==31) begin state<=WAIT; count<=32; end else count<=count+1;
        end
        WAIT: if(annul_i) state<=IDLE;
        else begin
          if(zero ? (count==1) : (count==33)) begin
            if(start_i) begin
              q=working[31:0]; r=working[63:32];
              if(signed_div_i) begin
                if(opdata1_i[31]!=opdata2_i[31]) q=(~q+1);
                if(opdata1_i[31]) r=(~r+1);
              end
              result_o<={r,q}; ready_o<=1; state<=DONE;
            end else state<=IDLE;
          end else count<=count+1;
        end
        DONE: if(!start_i) begin state<=IDLE; ready_o<=0; result_o<=0; end
      endcase
    end
  end
endmodule
