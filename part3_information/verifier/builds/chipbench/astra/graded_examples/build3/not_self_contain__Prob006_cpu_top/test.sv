`timescale 1ns/1ps
module tb;
 reg clk=0,reset_n=1,inputReady=0,drive=0;
 reg [15:0] bus_value=0;
 wire [15:0] data_ref,data_dut,address_ref,address_dut,num_ref,num_dut,out_ref,out_dut;
 wire read_ref,read_dut;
 assign data_ref=drive?bus_value:16'bz;
 assign data_dut=drive?bus_value:16'bz;
 RefModule reference(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.data(data_ref),.address(address_ref),.readM(read_ref),.num_inst(num_ref),.output_port(out_ref));
 TopModule candidate(.clk(clk),.reset_n(reset_n),.inputReady(inputReady),.data(data_dut),.address(address_dut),.readM(read_dut),.num_inst(num_dut),.output_port(out_dut));
 integer errors=0,samples=0,i,j;
 reg allow_early_load=0;reg [15:0] early_pc,early_count;
 reg [31:0] rng=32'h8213abcd;
 function automatic [31:0] rnd;
  begin rng=rng^(rng<<13);rng=rng^(rng>>17);rng=rng^(rng<<5);rnd=rng;end
 endfunction
 function automatic [15:0] rinst(input [1:0] rs,rt,rd,input [5:0] func);rinst={4'hf,rs,rt,rd,func};endfunction
 function automatic [15:0] iinst(input [3:0] op,input [1:0] rs,rt,input [7:0] imm);iinst={op,rs,rt,imm};endfunction
 task check;
  begin
   samples=samples+1;
   if(({read_dut,address_dut,num_dut,out_dut,data_dut}!=={read_ref,address_ref,num_ref,out_ref,data_ref}) &&
      !(allow_early_load && !read_ref &&
        ({read_dut,address_dut,num_dut,out_dut,data_dut} === {1'b1,early_pc,early_count,16'bz,data_ref})))begin
    errors=errors+1;if(errors<=8)$display("CPU mismatch t=%0t PC=%h count=%0d",$time,address_ref,num_ref);
   end
  end
 endtask
 task tick;
  begin #2;check();#2;clk=1;#1;check();#4;clk=0;#1;check();end
 endtask
 task reset_cpu;
  begin drive=0;inputReady=0;reset_n=0;#1;check();repeat(2)tick();reset_n=1;#1;check();end
 endtask
 // Scripted memory responds to one instruction at a time; all inputs are identical.
 task execute_instruction(input [15:0] ins,input integer waits,input [15:0] load_data);
  integer n;
  begin
   early_pc=address_ref+16'd1;early_count=num_ref+16'd1;
   drive=1;bus_value=ins;inputReady=0;
   repeat(waits)tick();inputReady=1;tick();inputReady=0;drive=0;
   tick();
   if(ins[15:12]==7||ins[15:12]==8||(ins[15:12]==15&&ins[5:0]==27))begin
    if(ins[15:12]!=8)begin drive=1;bus_value=load_data;end
    repeat(waits+1)tick();allow_early_load=(ins[15:12]==7);inputReady=1;tick();inputReady=0;drive=0;
    if(ins[15:12]!=8)tick();allow_early_load=0;
   end
  end
 endtask
 initial begin
  #2;reset_cpu();
  // Initial zeros, immediate sign extension and high-immediate placement.
  for(i=0;i<4;i=i+1)execute_instruction(rinst(i,0,0,28),i,0);
  for(i=0;i<4;i=i+1)begin execute_instruction(iinst(6,0,i,8'h81+i),i,0);execute_instruction(rinst(i,0,0,28),0,0);end
  execute_instruction(iinst(4,0,1,8'hff),2,0);execute_instruction(iinst(5,1,2,8'h80),0,0);
  for(i=0;i<8;i=i+1)for(j=0;j<4;j=j+1)begin
   execute_instruction(rinst(j,(j+1)%4,(j+2)%4,i),i%3,0);
   execute_instruction(rinst((j+2)%4,0,0,28),0,0);
  end
  // Loads, stores, output gating and memory wait states.
  for(i=0;i<24;i=i+1)begin
   execute_instruction(iinst(7,i%4,(i+1)%4,i*11),i%4,rnd());
   execute_instruction(rinst((i+1)%4,0,0,28),0,0);
   execute_instruction(iinst(8,i%4,(i+1)%4,8'hfd),i%3,0);
  end
  for(i=0;i<4;i=i+1)for(j=0;j<4;j=j+1)begin
   execute_instruction(iinst(i,j,j,8'hfb),1,0);
   execute_instruction(iinst(i,j,(j+1)%4,8'h07),2,0);
  end
  execute_instruction(16'h9fed,3,0);execute_instruction(16'ha123,0,0);execute_instruction(rinst(3,0,0,28),0,0);
  execute_instruction(rinst(1,0,2,26),1,0);execute_instruction(rinst(2,0,0,28),0,0);execute_instruction(rinst(0,0,0,25),1,0);

  for(i=0;i<180;i=i+1)begin
   execute_instruction(iinst(4+(rnd()%3),rnd(),rnd(),rnd()),i%4,0);
   execute_instruction(rinst(rnd(),rnd(),rnd(),rnd()%8),i%2,0);
   for(j=0;j<4;j=j+1)execute_instruction(rinst(j,0,0,28),0,0);
  end
  execute_instruction(rinst(0,0,0,29),0,0);repeat(8)tick();reset_cpu();
  for(i=0;i<4;i=i+1)execute_instruction(rinst(i,0,0,28),0,0);
  // Reset an instruction after capture, before writeback.
  drive=1;bus_value=iinst(6,0,2,8'haa);inputReady=1;tick();reset_cpu();execute_instruction(rinst(2,0,0,28),0,0);
  #2;check();$finish;
 end
 initial begin #20000000;$display("TIMEOUT");$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
